# Quick Start Guide - WineGlasses SaaS

## Prerequisites
- Python 3.8+
- PostgreSQL (for production) or SQLite (for development)
- Stripe account (for payments)

## Installation

1. **Clone and navigate to the project:**
   ```bash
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

## Configuration

1. **Copy secrets template:**
   ```bash
   cp .streamlit/secrets.toml.example .streamlit/secrets.toml
   ```

2. **Edit `.streamlit/secrets.toml` (or create a `.env`) with your settings:**
   ```toml
   ORDERPORT_API_KEY = "..."
   ORDERPORT_API_TOKEN = "..."
   DATABASE_URL = "sqlite:///orderport.db"
   JWT_SECRET_KEY = "your-random-secret-key"
   ENCRYPTION_KEY = "your-encryption-key"
   STRIPE_SECRET_KEY = "sk_test_..."
   STRIPE_PUBLISHABLE_KEY = "pk_test_..."
   STRIPE_WEBHOOK_SECRET = "whsec_..."
   ```

3. **Generate security keys:**
   ```python
   import secrets
   print("JWT_SECRET_KEY=" + secrets.token_urlsafe(32))
   print("ENCRYPTION_KEY=" + secrets.token_urlsafe(32))
   print("SECRET_KEY=" + secrets.token_urlsafe(32))
   ```

## Running the Application

1. **Initialize the database:**
   The database will be initialized automatically on first run, or you can run:
   ```bash
   python -c "from app.db.database import initialize_database; initialize_database()"
   ```

2. **Start the Streamlit server:**
   ```bash
   streamlit run app/main.py
   ```

3. **Access the application:**
   - Open your browser to `http://localhost:8501`
   - You'll be redirected to the login page
   - Register a new account to get started

## First Time Setup

1. **Register an account:**
   - Click "Register" on the login page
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

## Development vs Production

### Development (SQLite)
- Uses local SQLite database
- No additional setup required
- Good for testing and development
- Limited to single server

### Production (PostgreSQL)
- Requires PostgreSQL database
- Better performance and scalability
- Supports multiple concurrent users
- Requires cloud hosting (Railway, Render, AWS, etc.)

## Troubleshooting

### Database Connection Issues
- Check `DATABASE_URL` in `.env` file
- For PostgreSQL, verify database is running and accessible
- Check firewall rules if connecting to remote database

### Authentication Issues
- Clear browser cookies and try again
- Check that `JWT_SECRET_KEY` is set
- Verify database tables are created (organizations, users, sessions)

### Stripe Issues
- Verify Stripe API keys are correct
- Check Stripe webhook endpoint is configured
- Ensure webhook secret matches in `.env` file

### Import Errors
- Make sure all dependencies are installed: `pip install -r requirements.txt`
- Check Python version (3.8+ required)
- Verify virtual environment is activated

## Next Steps

1. **Set up Stripe products:**
   - Create subscription products in Stripe Dashboard
   - Set up webhook endpoint
   - Configure customer portal

2. **Deploy to production:**
   - See `DEPLOYMENT.md` for detailed instructions
   - Set up PostgreSQL database
   - Configure environment variables
   - Deploy to cloud platform

### Streamlit Community Cloud
- Push the project to GitHub and create an app at [share.streamlit.io](https://share.streamlit.io/)
- Set `app/main.py` as the entry point and choose Python 3.11+
- Copy `.streamlit/secrets.toml` into the Streamlit Secrets manager
- Deploy and monitor logs directly from the Streamlit Cloud dashboard

3. **Customize for your needs:**
   - Update plan tiers and pricing
   - Customize email templates
   - Configure additional features

## Support

For issues or questions:
- Check `IMPLEMENTATION_SUMMARY.md` for implementation details
- See `DEPLOYMENT.md` for deployment instructions
- Contact support@wineglasses.com

