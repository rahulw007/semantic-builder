"""
Django management command for cache maintenance tasks.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta

from query_engine.cache_service import query_cache
from query_engine.models import QueryCache


class Command(BaseCommand):
    help = 'Perform cache maintenance tasks'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear-expired',
            action='store_true',
            help='Clear expired cache entries',
        )
        parser.add_argument(
            '--clear-all',
            action='store_true',
            help='Clear all cache entries',
        )
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show cache statistics',
        )
        parser.add_argument(
            '--cleanup-old',
            type=int,
            help='Remove cache entries older than N days',
        )

    def handle(self, *args, **options):
        if options['clear_expired']:
            self.clear_expired_cache()
        
        if options['clear_all']:
            self.clear_all_cache()
        
        if options['stats']:
            self.show_cache_stats()
        
        if options['cleanup_old']:
            self.cleanup_old_entries(options['cleanup_old'])

    def clear_expired_cache(self):
        """Clear expired cache entries."""
        self.stdout.write("Clearing expired cache entries...")
        deleted_count = query_cache.clear_expired_cache()
        self.stdout.write(
            self.style.SUCCESS(f'Successfully cleared {deleted_count} expired cache entries')
        )

    def clear_all_cache(self):
        """Clear all cache entries."""
        self.stdout.write("Clearing all cache entries...")
        
        # Clear Redis cache
        from django.core.cache import cache
        cache.clear()
        
        # Clear database cache
        deleted_count = QueryCache.objects.all().delete()[0]
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully cleared all cache entries ({deleted_count} from database)')
        )

    def show_cache_stats(self):
        """Display cache statistics."""
        self.stdout.write("Cache Statistics:")
        self.stdout.write("-" * 50)
        
        stats = query_cache.get_cache_stats()
        
        self.stdout.write(f"Total entries: {stats.get('total_entries', 0)}")
        self.stdout.write(f"Total size: {stats.get('total_size_mb', 0)} MB")
        self.stdout.write(f"Total hits: {stats.get('total_hits', 0)}")
        self.stdout.write(f"Average hits per entry: {stats.get('average_hits_per_entry', 0)}")
        
        if stats.get('oldest_entry'):
            self.stdout.write(f"Oldest entry: {stats['oldest_entry']}")
        if stats.get('newest_entry'):
            self.stdout.write(f"Newest entry: {stats['newest_entry']}")
        
        redis_info = stats.get('redis_info', {})
        if redis_info.get('connected'):
            self.stdout.write(f"Redis memory usage: {redis_info.get('used_memory', 'Unknown')}")
            self.stdout.write(f"Redis connected clients: {redis_info.get('connected_clients', 0)}")
        else:
            self.stdout.write(self.style.ERROR("Redis connection failed"))

    def cleanup_old_entries(self, days):
        """Remove cache entries older than specified days."""
        cutoff_date = timezone.now() - timedelta(days=days)
        
        self.stdout.write(f"Removing cache entries older than {days} days...")
        
        old_entries = QueryCache.objects.filter(created_at__lt=cutoff_date)
        
        # Clear from Redis
        from django.core.cache import cache
        for entry in old_entries:
            cache.delete(entry.cache_key)
        
        # Clear from database
        deleted_count = old_entries.delete()[0]
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully removed {deleted_count} old cache entries')
        )