# WineGlasses - Multi-Tenant OrderPort Dashboard SaaS

A cloud-based, multi-tenant SaaS application for managing OrderPort data with user authentication, subscription billing, and comprehensive reporting.

## Features

- 🔐 **Multi-user Authentication** - Secure user registration and login with role-based access control
- 🏢 **Multi-tenancy** - Each organization has isolated data and settings
- 💳 **Stripe Integration** - Subscription billing with multiple plan tiers
- 📊 **Comprehensive Reports** - Sales, customers, products, wine clubs, and reservations
- 🔄 **Data Synchronization** - Sync data from OrderPort API
- ☁️ **Cloud-Ready** - Supports both SQLite (development) and PostgreSQL (production)

## Quick Start

### Prerequisites
- Python 3.8+
- PostgreSQL (for production) or SQLite (for development)
- Stripe account (for payments)

### Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd WineGlasses
   ```

2. **Create virtual environment:**
   ```bash
   python -m venv .venv
   ```

3. **Activate virtual environment:**
   - Windows: `.venv\Scripts\Activate.ps1`
   - Linux/Mac: `source .venv/bin/activate`

4. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Configure environment variables:**
   - Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and set your keys, **or**
   - Create an `.env` file with the same keys if you prefer environment variables locally.

6. **Initialize database:**
   The database will be initialized automatically on first run, or manually:
   ```bash
   python -c "from app.db.database import initialize_database; initialize_database()"
   ```

7. **Run the application:**
   ```bash
   streamlit run app/main.py
   ```

8. **Access the application:**
   - Open your browser to `http://localhost:8501`
   - Register a new account
   - Configure your OrderPort API credentials in Settings

## Configuration

### Environment Variables

Required environment variables / secrets:

- `DATABASE_URL` - Database connection string
- `STRIPE_SECRET_KEY` - Stripe API secret key
- `STRIPE_PUBLISHABLE_KEY` - Stripe publishable key
- `STRIPE_WEBHOOK_SECRET` - Stripe webhook secret
- `JWT_SECRET_KEY` - JWT token signing key
- `ENCRYPTION_KEY` - Encryption key for sensitive data
- `SECRET_KEY` - Application secret key

### Database Setup

#### Development (SQLite)
```env
DATABASE_URL=sqlite:///orderport.db
```

#### Production (PostgreSQL)
```env
DATABASE_URL=postgresql://user:password@host:5432/database
```

## Usage

### First Time Setup

1. **Register an account:**
   - Go to the registration page
   - Enter your organization name and email
   - Create a password
   - You'll be automatically logged in

2. **Configure OrderPort API:**
   - Go to Settings page
   - Enter your OrderPort Client ID
   - Enter your OrderPort API Key
   - Click "Save All Settings"

3. **Sync data:**
   - Go to Settings page
   - Click "Sync All Data" to import your OrderPort data

### User Roles

- **Owner** - Full access to organization settings and billing
- **Admin** - Manage users and settings
- **Finance** - Access to financial reports
- **Ops** - Operational reports and data management
- **Analyst** - View reports and analytics
- **Viewer** - Read-only access

### Subscription Plans

- **Free** - 1 user, 1K API calls/month, 30 days retention
- **Starter** - 5 users, 10K API calls/month, 90 days retention ($29/month)
- **Professional** - 20 users, 100K API calls/month, 1 year retention ($99/month)
- **Enterprise** - Unlimited users, unlimited API calls, unlimited retention (Custom pricing)

## Architecture

### Database
- **SQLite** - For development and testing
- **PostgreSQL** - For production (recommended)

### Authentication
- Session-based authentication with tokens
- Password hashing using bcrypt
- JWT tokens for API access (optional)

### Multi-Tenancy
- Organization-scoped data isolation
- Organization-specific API credentials
- Tenant context management

### Billing
- Stripe subscriptions
- Webhook handlers for subscription events
- Payment history tracking

## Deployment

See `DEPLOYMENT.md` for detailed deployment instructions.

### Quick Streamlit Cloud Launch
- Push the repo to GitHub and create an app at [share.streamlit.io](https://share.streamlit.io/)
- Point the app to `app/main.py` and set Python 3.11+
- Copy `.streamlit/secrets.toml.example` into Streamlit Secrets and deploy

### Supported Platforms
- Railway
- Render
- Heroku
- AWS
- Azure
- GCP

## Development

### Project Structure
```
WineGlasses/
├── app/
│   ├── auth/          # Authentication and authorization
│   ├── billing/       # Stripe integration
│   ├── core/          # Core utilities
│   ├── db/            # Database layer
│   ├── pages/         # Streamlit pages
│   ├── services/      # Business logic
│   └── components/    # UI components
├── .env.example       # Environment variables template
├── requirements.txt   # Python dependencies
└── README.md          # This file
```

### Running Tests
```bash
# TODO: Add tests
pytest
```

### Code Style
```bash
# TODO: Add linting
black .
flake8 .
```

## Security

- Passwords are hashed using bcrypt
- API keys are encrypted using Fernet
- Sessions expire after 7 days
- SQL injection prevention (parameterized queries)
- Organization data isolation

## Support

For issues or questions:
- Check `IMPLEMENTATION_SUMMARY.md` for implementation details
- See `DEPLOYMENT.md` for deployment instructions
- See `QUICK_START.md` for quick start guide
- Contact support@wineglasses.com

## License

[Your License Here]

## Changelog

### Version 2.0.0
- Multi-tenant SaaS architecture
- User authentication and authorization
- Stripe subscription billing
- PostgreSQL support
- Organization-scoped data isolation

### Version 1.0.0
- Initial release
- Single-user local application
- SQLite database
- OrderPort API integration
