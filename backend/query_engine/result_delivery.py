"""
Result delivery service for query results with multiple output formats,
pagination, and streaming capabilities.
"""

import csv
import json
import io
import logging
from typing import Any, Dict, List, Optional, Union, Iterator, Generator
from datetime import datetime
from dataclasses import asdict

from django.http import HttpResponse, StreamingHttpResponse
from django.core.paginator import Paginator
from rest_framework.response import Response
from rest_framework import status

from .query_models import QueryResult, ResultMetadata

logger = logging.getLogger(__name__)


class ResultFormatter:
    """Handles formatting query results into different output formats."""
    
    @staticmethod
    def to_json(query_result: QueryResult, pretty: bool = False) -> str:
        """Format result as JSON."""
        result_dict = {
            'data': query_result.data,
            'metadata': asdict(query_result.metadata),
            'execution_stats': asdict(query_result.execution_stats),
            'cache_info': asdict(query_result.cache_info)
        }
        
        if pretty:
            return json.dumps(result_dict, indent=2, default=str)
        return json.dumps(result_dict, default=str)
    
    @staticmethod
    def to_csv(query_result: QueryResult) -> str:
        """Format result as CSV."""
        if not query_result.data:
            return ""
        
        output = io.StringIO()
        
        # Get column names from first row or metadata
        if query_result.data:
            fieldnames = list(query_result.data[0].keys())
        else:
            fieldnames = [col.name for col in query_result.metadata.columns]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for row in query_result.data:
            # Convert any non-string values to strings for CSV
            csv_row = {k: str(v) if v is not None else '' for k, v in row.items()}
            writer.writerow(csv_row)
        
        return output.getvalue()
    
    @staticmethod
    def to_excel_bytes(query_result: QueryResult) -> bytes:
        """Format result as Excel file (returns bytes)."""
        try:
            import pandas as pd
            
            # Convert to DataFrame
            df = pd.DataFrame(query_result.data)
            
            # Create Excel file in memory
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Query Results', index=False)
                
                # Add metadata sheet
                metadata_df = pd.DataFrame([
                    {'Property': 'Row Count', 'Value': query_result.metadata.row_count},
                    {'Property': 'Execution Time (s)', 'Value': query_result.metadata.execution_time},
                    {'Property': 'Engine', 'Value': query_result.metadata.engine},
                    {'Property': 'Cached', 'Value': query_result.cache_info.cached},
                    {'Property': 'Generated At', 'Value': datetime.now().isoformat()}
                ])
                metadata_df.to_excel(writer, sheet_name='Metadata', index=False)
            
            return output.getvalue()
            
        except ImportError:
            logger.error("pandas and openpyxl required for Excel export")
            raise ValueError("Excel export not available - missing dependencies")
    
    @staticmethod
    def to_parquet_bytes(query_result: QueryResult) -> bytes:
        """Format result as Parquet file (returns bytes)."""
        try:
            import pandas as pd
            
            # Convert to DataFrame
            df = pd.DataFrame(query_result.data)
            
            # Create Parquet file in memory
            output = io.BytesIO()
            df.to_parquet(output, index=False)
            
            return output.getvalue()
            
        except ImportError:
            logger.error("pandas and pyarrow required for Parquet export")
            raise ValueError("Parquet export not available - missing dependencies")


class ResultPaginator:
    """Handles pagination of large query results."""
    
    def __init__(self, page_size: int = 100):
        self.page_size = page_size
    
    def paginate_result(self, query_result: QueryResult, page: int = 1) -> Dict[str, Any]:
        """Paginate query result data."""
        paginator = Paginator(query_result.data, self.page_size)
        
        try:
            page_obj = paginator.page(page)
        except Exception as e:
            logger.error(f"Pagination error: {e}")
            raise ValueError(f"Invalid page number: {page}")
        
        return {
            'data': list(page_obj),
            'pagination': {
                'page': page,
                'page_size': self.page_size,
                'total_pages': paginator.num_pages,
                'total_count': paginator.count,
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous(),
                'next_page': page_obj.next_page_number() if page_obj.has_next() else None,
                'previous_page': page_obj.previous_page_number() if page_obj.has_previous() else None
            },
            'metadata': asdict(query_result.metadata),
            'execution_stats': asdict(query_result.execution_stats),
            'cache_info': asdict(query_result.cache_info)
        }


class ResultStreamer:
    """Handles streaming of large query results."""
    
    @staticmethod
    def stream_json(query_result: QueryResult, chunk_size: int = 1000) -> Generator[str, None, None]:
        """Stream result as JSON chunks."""
        # Start JSON response
        yield '{"data": ['
        
        # Stream data in chunks
        for i, row in enumerate(query_result.data):
            if i > 0:
                yield ','
            if i % chunk_size == 0 and i > 0:
                yield '\n'  # Add newlines for readability
            yield json.dumps(row, default=str)
        
        # End data array and add metadata
        yield '], "metadata": '
        yield json.dumps(asdict(query_result.metadata), default=str)
        yield ', "execution_stats": '
        yield json.dumps(asdict(query_result.execution_stats), default=str)
        yield ', "cache_info": '
        yield json.dumps(asdict(query_result.cache_info), default=str)
        yield '}'
    
    @staticmethod
    def stream_csv(query_result: QueryResult) -> Generator[str, None, None]:
        """Stream result as CSV chunks."""
        if not query_result.data:
            return
        
        # Get column names
        fieldnames = list(query_result.data[0].keys())
        
        # Yield header
        yield ','.join(fieldnames) + '\n'
        
        # Yield data rows
        for row in query_result.data:
            csv_row = [str(row.get(field, '')) for field in fieldnames]
            yield ','.join(csv_row) + '\n'


class ResultDeliveryService:
    """Main service for delivering query results in various formats."""
    
    def __init__(self):
        self.formatter = ResultFormatter()
        self.paginator = ResultPaginator()
        self.streamer = ResultStreamer()
    
    def deliver_result(self, query_result: QueryResult, 
                      format_type: str = 'json',
                      page: Optional[int] = None,
                      page_size: Optional[int] = None,
                      stream: bool = False,
                      **kwargs) -> Union[Response, HttpResponse, StreamingHttpResponse]:
        """
        Deliver query result in the specified format.
        
        Args:
            query_result: The query result to deliver
            format_type: Output format ('json', 'csv', 'excel', 'parquet')
            page: Page number for pagination (optional)
            page_size: Page size for pagination (optional)
            stream: Whether to stream the response for large results
            **kwargs: Additional format-specific options
        """
        try:
            # Handle pagination if requested
            if page is not None:
                if page_size:
                    self.paginator.page_size = page_size
                
                paginated_result = self.paginator.paginate_result(query_result, page)
                
                if format_type == 'json':
                    return Response(paginated_result)
                else:
                    # For other formats, create a new QueryResult with paginated data
                    paginated_query_result = QueryResult(
                        data=paginated_result['data'],
                        metadata=query_result.metadata,
                        execution_stats=query_result.execution_stats,
                        cache_info=query_result.cache_info
                    )
                    return self._format_result(paginated_query_result, format_type, stream, **kwargs)
            
            # Handle streaming if requested and format supports it
            if stream and format_type in ['json', 'csv']:
                return self._stream_result(query_result, format_type)
            
            # Regular formatting
            return self._format_result(query_result, format_type, stream=False, **kwargs)
            
        except Exception as e:
            logger.error(f"Error delivering result: {e}")
            return Response({
                'error': 'Failed to deliver result',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _format_result(self, query_result: QueryResult, format_type: str, 
                      stream: bool = False, **kwargs) -> Union[Response, HttpResponse]:
        """Format result in the specified format."""
        if format_type == 'json':
            pretty = kwargs.get('pretty', False)
            json_data = self.formatter.to_json(query_result, pretty=pretty)
            
            if stream:
                return StreamingHttpResponse(
                    iter([json_data]),
                    content_type='application/json'
                )
            else:
                # Parse back to dict for DRF Response
                return Response(json.loads(json_data))
        
        elif format_type == 'csv':
            csv_data = self.formatter.to_csv(query_result)
            response = HttpResponse(csv_data, content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="query_results.csv"'
            return response
        
        elif format_type == 'excel':
            excel_data = self.formatter.to_excel_bytes(query_result)
            response = HttpResponse(
                excel_data,
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = 'attachment; filename="query_results.xlsx"'
            return response
        
        elif format_type == 'parquet':
            parquet_data = self.formatter.to_parquet_bytes(query_result)
            response = HttpResponse(parquet_data, content_type='application/octet-stream')
            response['Content-Disposition'] = 'attachment; filename="query_results.parquet"'
            return response
        
        else:
            return Response({
                'error': f'Unsupported format: {format_type}',
                'supported_formats': ['json', 'csv', 'excel', 'parquet']
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _stream_result(self, query_result: QueryResult, format_type: str) -> StreamingHttpResponse:
        """Stream result in the specified format."""
        if format_type == 'json':
            response = StreamingHttpResponse(
                self.streamer.stream_json(query_result),
                content_type='application/json'
            )
        elif format_type == 'csv':
            response = StreamingHttpResponse(
                self.streamer.stream_csv(query_result),
                content_type='text/csv'
            )
            response['Content-Disposition'] = 'attachment; filename="query_results.csv"'
        else:
            raise ValueError(f"Streaming not supported for format: {format_type}")
        
        return response
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported output formats."""
        return ['json', 'csv', 'excel', 'parquet']
    
    def estimate_response_size(self, query_result: QueryResult, format_type: str) -> int:
        """Estimate the size of the response in bytes."""
        if format_type == 'json':
            # Rough estimate: JSON is typically 2-3x the size of raw data
            return len(json.dumps(query_result.data, default=str)) * 2
        elif format_type == 'csv':
            # Estimate CSV size
            if query_result.data:
                sample_row = query_result.data[0]
                avg_row_size = sum(len(str(v)) for v in sample_row.values()) + len(sample_row)  # Add commas
                return avg_row_size * len(query_result.data)
        elif format_type in ['excel', 'parquet']:
            # These are typically compressed, so smaller than JSON
            return len(json.dumps(query_result.data, default=str))
        
        return 0


# Global service instance
result_delivery_service = ResultDeliveryService()