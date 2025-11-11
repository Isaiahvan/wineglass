# Deployment Guide for WineGlasses SaaS

This guide covers deploying the WineGlasses multi-tenant SaaS application to the cloud.

## Streamlit Community Cloud (Zero-Cost Launch)

Streamlit Community Cloud is the fastest path to a free hosted demo. The platform installs
packages from `requirements.txt`, runs the app with `streamlit run app/main.py`, and lets you
manage secrets via the web UI.

1. Push this repository (or a fork) to GitHub.
2. Sign in at [share.streamlit.io](https://share.streamlit.io/) and create a new app pointing to the repo.
3. Choose the default branch and set the main file to `app/main.py`.
4. Under **Advanced settings → Python version**, select a 3.10+ runtime (3.11 recommended).
5. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` locally **or** paste the same keys into the Streamlit Cloud Secrets manager. At minimum provide:
   - `ORDERPORT_API_KEY` / `ORDERPORT_API_TOKEN`
   - `DATABASE_URL` (keep the default SQLite URL for demos, upgrade to PostgreSQL for production)
   - `JWT_SECRET_KEY` and `ENCRYPTION_KEY`
   - Stripe keys if billing features are required
6. Deploy the app. Streamlit will install dependencies and launch the dashboard automatically.

### Verify Deployment
- Open the deployed URL and confirm the login screen renders.
- Create a test user, log in, and ensure navigation works across reports/settings/billing.
- Use the **Manage App → Logs** panel in Streamlit Cloud to watch for missing secrets or import errors.
- Trigger a background sync and verify the sidebar progress widget updates.

### Free Tier Limits to Remember
- Apps sleep after roughly 15 minutes of inactivity (first request wakes them automatically).
- Resource limits: ~1 GB RAM, shared CPU, outbound network only (no inbound webhooks).
- Secrets are stored per app—rotate them via the Streamlit Cloud UI when needed.

> **Persistence note:** Streamlit Community Cloud containers are ephemeral. SQLite writes persist
> only while the app session is active. For long-lived datasets use a managed PostgreSQL database
> and update `DATABASE_URL` accordingly.

## Prerequisites

- PostgreSQL database (Railway, Render, AWS RDS, etc.)
- Stripe account with API keys
- Cloud hosting platform (Railway, Render, Heroku, AWS, etc.)
- Domain name (optional but recommended)

## Environment Variables

Set the following environment variables in your deployment platform:

### Database
- `DATABASE_URL`: PostgreSQL connection string
  - Example: `postgresql://user:password@host:5432/database`

### Stripe
- `STRIPE_SECRET_KEY`: Your Stripe secret key
- `STRIPE_PUBLISHABLE_KEY`: Your Stripe publishable key
- `STRIPE_WEBHOOK_SECRET`: Stripe webhook signing secret

### Security
- `JWT_SECRET_KEY`: Random secret for JWT token signing
- `ENCRYPTION_KEY`: Fernet encryption key for sensitive data
- `SECRET_KEY`: Application secret key

### Email (Optional)
- `EMAIL_SMTP_HOST`: SMTP server hostname
- `EMAIL_SMTP_PORT`: SMTP server port
- `EMAIL_SMTP_USER`: SMTP username
- `EMAIL_SMTP_PASSWORD`: SMTP password
- `EMAIL_FROM_ADDRESS`: From address for emails

### Application
- `APP_URL`: Your application URL (for webhooks and email links)
- `ENVIRONMENT`: `production` or `development`

## Database Setup

### 1. Create PostgreSQL Database

On your chosen platform, create a PostgreSQL database and note the connection string.

### 2. Initialize Schema

The schema will be automatically initialized on first run. Alternatively, you can run:

```bash
python -c "from app.db.database import initialize_database; initialize_database()"
```

### 3. Run Migrations

If migrating from SQLite, you'll need to:
1. Export data from SQLite
2. Import into PostgreSQL with organization_id set appropriately

## Stripe Setup

### 1. Create Products and Prices

In your Stripe Dashboard, create subscription products:
- Starter: $29/month
- Professional: $99/month
- Enterprise: Custom pricing

### 2. Set Up Webhooks

1. Go to Stripe Dashboard > Developers > Webhooks
2. Add endpoint: `https://your-domain.com/webhooks/stripe`
3. Select events to listen for:
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `invoice.payment_succeeded`
   - `invoice.payment_failed`
4. Copy the webhook signing secret to `STRIPE_WEBHOOK_SECRET`

### 3. Configure Customer Portal

In Stripe Dashboard > Settings > Billing > Customer portal:
- Enable customer portal
- Configure allowed features

## Deployment Platforms

### Railway

1. Create a new project on Railway
2. Add PostgreSQL service
3. Add your application code
4. Set environment variables
5. Deploy

### Render

1. Create a new Web Service on Render
2. Connect your repository
3. Add PostgreSQL database
4. Set environment variables
5. Deploy

### Heroku

1. Create a new Heroku app
2. Add Heroku Postgres addon
3. Set environment variables using `heroku config:set`
4. Deploy using Git

### AWS

1. Create RDS PostgreSQL instance
2. Create EC2 instance or use ECS/Fargate
3. Set up Application Load Balancer
4. Configure security groups
5. Deploy application

## Webhook Endpoint

The application includes a Flask webhook handler for Stripe events. You can:

1. Run it as a separate service:
   ```bash
   python -m app.billing.webhooks
   ```

2. Or integrate it into your main Streamlit app using a reverse proxy

3. Or use a service like ngrok for local testing:
   ```bash
   ngrok http 8501
   ```

## SSL/TLS

Ensure your application uses HTTPS in production:
- Use a reverse proxy (nginx, Caddy)
- Or use platform-provided SSL (Railway, Render, Heroku)

## Monitoring

Set up monitoring for:
- Database connection health
- Stripe webhook delivery
- Application errors
- User authentication issues

## Backup Strategy

1. Regular database backups (daily recommended)
2. Backup encryption keys securely
3. Test restore procedures regularly

## Security Checklist

- [ ] All environment variables set securely
- [ ] Database credentials encrypted
- [ ] HTTPS enabled
- [ ] Stripe webhooks verified
- [ ] Rate limiting configured
- [ ] CORS configured properly
- [ ] SQL injection prevention (using parameterized queries)
- [ ] XSS prevention
- [ ] CSRF protection

## Post-Deployment

1. Create your first admin user
2. Test registration flow
3. Test Stripe integration
4. Verify webhook delivery
5. Test data synchronization
6. Monitor error logs

## Troubleshooting

### Database Connection Issues
- Verify `DATABASE_URL` is correct
- Check database is accessible from your deployment platform
- Verify firewall rules allow connections

### Stripe Webhook Issues
- Verify webhook URL is accessible
- Check webhook signing secret is correct
- Review webhook delivery logs in Stripe Dashboard

### Authentication Issues
- Verify `JWT_SECRET_KEY` is set
- Check session storage is working
- Verify cookies are being set correctly

## Support

For issues, contact support@wineglasses.com or check the documentation.

