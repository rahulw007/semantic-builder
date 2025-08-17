# AI-Powered Semantic Data Platform

A comprehensive data analytics solution that combines a semantic layer with artificial intelligence to provide unified access to multiple data sources.

## Architecture

The platform follows a three-tier architecture:

- **Frontend**: Angular 17+ application with TypeScript and Angular Material
- **Backend**: Django 4.2+ with REST API and semantic layer
- **Data Tier**: Support for multiple SQL engines (Snowflake, DuckDB, BigQuery)

## Project Structure

```
├── frontend/           # Angular frontend application
│   ├── src/
│   │   ├── app/
│   │   │   ├── features/      # Feature modules
│   │   │   ├── shared/        # Shared components and interfaces
│   │   │   └── ...
│   │   └── ...
├── backend/            # Django backend application
│   ├── semantic_platform/     # Django project
│   ├── catalog/              # Catalog management app
│   ├── query_engine/         # Query processing app
│   ├── ai_service/           # AI integration app
│   └── ...
├── shared/             # Shared data models and utilities
│   └── models/         # Core data models
└── ...
```

## Getting Started

### Prerequisites

- Node.js 18+ and npm
- Python 3.11+
- PostgreSQL 13+
- Redis 6+

### Frontend Setup

```bash
cd frontend
npm install
npm start
```

The Angular development server will start on `http://localhost:4200`.

### Backend Setup

```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The Django development server will start on `http://localhost:8000`.

## Features

- **Model Explorer**: Browse and search the semantic catalog
- **Model Builder**: Create and edit semantic model definitions
- **Natural Language Query**: Ask data questions in plain English
- **Multi-Engine Support**: Query across Snowflake, DuckDB, and BigQuery
- **AI-Powered Assistance**: Get suggestions for joins, metrics, and code generation
- **Security & Governance**: Role-based access control and audit logging

## Development

This project follows a spec-driven development approach. See the `.kiro/specs/ai-semantic-data-platform/` directory for detailed requirements, design, and implementation tasks.

## License

[License information to be added]