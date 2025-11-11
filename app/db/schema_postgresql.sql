-- PostgreSQL schema for multi-tenant SaaS application
-- This schema includes organization and user management, Stripe billing, and multi-tenancy support

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Meta table for application configuration
CREATE TABLE IF NOT EXISTS meta (
  key VARCHAR(255) PRIMARY KEY,
  value TEXT
);

-- Organizations table (multi-tenancy root)
CREATE TABLE IF NOT EXISTS organizations (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  name VARCHAR(255) NOT NULL,
  stripe_customer_id VARCHAR(255) UNIQUE,
  stripe_subscription_id VARCHAR(255) UNIQUE,
  plan_tier VARCHAR(50) NOT NULL DEFAULT 'free',
  orderport_client_id INTEGER,
  orderport_api_key_encrypted TEXT,
  orderport_api_token_encrypted TEXT,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_active BOOLEAN NOT NULL DEFAULT true
);

CREATE INDEX IF NOT EXISTS idx_organizations_stripe_customer ON organizations(stripe_customer_id);
CREATE INDEX IF NOT EXISTS idx_organizations_stripe_subscription ON organizations(stripe_subscription_id);
CREATE INDEX IF NOT EXISTS idx_organizations_plan_tier ON organizations(plan_tier);

-- Users table
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  role VARCHAR(50) NOT NULL DEFAULT 'viewer',
  first_name VARCHAR(255),
  last_name VARCHAR(255),
  is_email_verified BOOLEAN NOT NULL DEFAULT false,
  email_verification_token VARCHAR(255),
  password_reset_token VARCHAR(255),
  password_reset_expires_at TIMESTAMP WITH TIME ZONE,
  last_login_at TIMESTAMP WITH TIME ZONE,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_active BOOLEAN NOT NULL DEFAULT true
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_organization_id ON users(organization_id);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- Sessions table for user authentication
CREATE TABLE IF NOT EXISTS sessions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token VARCHAR(255) NOT NULL UNIQUE,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_accessed_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_token ON sessions(token);
CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at);

-- Subscriptions table for Stripe billing
CREATE TABLE IF NOT EXISTS subscriptions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  stripe_subscription_id VARCHAR(255) NOT NULL UNIQUE,
  plan_tier VARCHAR(50) NOT NULL,
  status VARCHAR(50) NOT NULL,
  current_period_start TIMESTAMP WITH TIME ZONE NOT NULL,
  current_period_end TIMESTAMP WITH TIME ZONE NOT NULL,
  cancel_at_period_end BOOLEAN NOT NULL DEFAULT false,
  canceled_at TIMESTAMP WITH TIME ZONE,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_subscriptions_organization_id ON subscriptions(organization_id);
CREATE INDEX IF NOT EXISTS idx_subscriptions_stripe_subscription_id ON subscriptions(stripe_subscription_id);
CREATE INDEX IF NOT EXISTS idx_subscriptions_status ON subscriptions(status);

-- Payment history table
CREATE TABLE IF NOT EXISTS payment_history (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  stripe_payment_intent_id VARCHAR(255) UNIQUE,
  stripe_invoice_id VARCHAR(255),
  amount DECIMAL(10, 2) NOT NULL,
  currency VARCHAR(3) NOT NULL DEFAULT 'usd',
  status VARCHAR(50) NOT NULL,
  description TEXT,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_payment_history_organization_id ON payment_history(organization_id);
CREATE INDEX IF NOT EXISTS idx_payment_history_stripe_payment_intent_id ON payment_history(stripe_payment_intent_id);
CREATE INDEX IF NOT EXISTS idx_payment_history_created_at ON payment_history(created_at);

-- Customers table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS customers (
  customerNumber INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  firstName VARCHAR(255),
  lastName VARCHAR(255),
  email VARCHAR(255),
  phone VARCHAR(50),
  company VARCHAR(255),
  address TEXT,
  city VARCHAR(100),
  state VARCHAR(50),
  zipCode VARCHAR(20),
  country VARCHAR(50),
  lastUpdatedDateTime TIMESTAMP WITH TIME ZONE,
  PRIMARY KEY (customerNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_customers_organization_id ON customers(organization_id);
CREATE INDEX IF NOT EXISTS idx_customers_email ON customers(email);
CREATE INDEX IF NOT EXISTS idx_customers_clientId ON customers(clientId);

-- Catalog table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS catalog (
  opsku VARCHAR(255) NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  title VARCHAR(255),
  partNo VARCHAR(100),
  productType VARCHAR(100),
  productSubType VARCHAR(100),
  status VARCHAR(50),
  retailPrice DECIMAL(10, 2),
  overview TEXT,
  imageThumb TEXT,
  imageLarge TEXT,
  imageOriginal TEXT,
  lastUpdatedDateTime TIMESTAMP WITH TIME ZONE,
  PRIMARY KEY (opsku, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_catalog_organization_id ON catalog(organization_id);
CREATE INDEX IF NOT EXISTS idx_catalog_productType ON catalog(productType);

-- Orders table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS orders (
  orderNumber INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  customerNumber INTEGER,
  saleDate DATE,
  saleLocation VARCHAR(255),
  orderSource VARCHAR(100),
  customerClass VARCHAR(100),
  totalTax DECIMAL(10, 2),
  subTotal DECIMAL(10, 2),
  totalCost DECIMAL(10, 2),
  orderStatus VARCHAR(50),
  originalOrderSource VARCHAR(100),
  cashier VARCHAR(255),
  deliveryMethod VARCHAR(100),
  billCountry VARCHAR(50),
  billState VARCHAR(50),
  shipCountry VARCHAR(50),
  shipState VARCHAR(50),
  shipCounty VARCHAR(100),
  couponCode VARCHAR(100),
  appVersion VARCHAR(50),
  deviceName VARCHAR(255),
  PRIMARY KEY (orderNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_orders_organization_id ON orders(organization_id);
CREATE INDEX IF NOT EXISTS idx_orders_saleDate ON orders(saleDate);
CREATE INDEX IF NOT EXISTS idx_orders_customerNumber ON orders(customerNumber);
CREATE INDEX IF NOT EXISTS idx_orders_clientId ON orders(clientId);

-- Order line items table
CREATE TABLE IF NOT EXISTS order_line_items (
  id SERIAL PRIMARY KEY,
  orderNumber INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  productType VARCHAR(100),
  productCategory VARCHAR(100),
  productTitle VARCHAR(255),
  oPSKU VARCHAR(255),
  qty INTEGER,
  unitPrice DECIMAL(10, 2),
  totalDiscount DECIMAL(10, 2),
  taxableAmount DECIMAL(10, 2),
  salesTaxRate DECIMAL(10, 4),
  productSalesTax DECIMAL(10, 2),
  revenue DECIMAL(10, 2),
  netRevenue DECIMAL(10, 2),
  productBrand VARCHAR(255),
  productVintage VARCHAR(50),
  productVarietal VARCHAR(100),
  productVendor VARCHAR(255),
  alcoholLevel VARCHAR(50),
  isSparklingWine INTEGER DEFAULT 0,
  isArtificiallyCarbonated INTEGER DEFAULT 0,
  FOREIGN KEY (orderNumber, organization_id) REFERENCES orders(orderNumber, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_items_organization_id ON order_line_items(organization_id);
CREATE INDEX IF NOT EXISTS idx_items_orderNumber ON order_line_items(orderNumber);
CREATE INDEX IF NOT EXISTS idx_items_oPSKU ON order_line_items(oPSKU);

-- Reservations table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS reservations (
  id INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  start TIMESTAMP WITH TIME ZONE,
  end TIMESTAMP WITH TIME ZONE,
  email VARCHAR(255),
  customerNumber INTEGER,
  firstName VARCHAR(255),
  lastName VARCHAR(255),
  occupants INTEGER,
  status VARCHAR(50),
  phone VARCHAR(50),
  locationUuid VARCHAR(255),
  tastingRoomName VARCHAR(255),
  areaId INTEGER,
  areaName VARCHAR(255),
  PRIMARY KEY (id, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_reservations_organization_id ON reservations(organization_id);
CREATE INDEX IF NOT EXISTS idx_reservations_start ON reservations(start);
CREATE INDEX IF NOT EXISTS idx_reservations_customerNumber ON reservations(customerNumber);

-- Wine clubs table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS wine_clubs (
  id INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clubName VARCHAR(255),
  buildShipmentMode VARCHAR(100),
  description TEXT,
  PRIMARY KEY (id, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_wine_clubs_organization_id ON wine_clubs(organization_id);

-- Wine club members table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS wine_club_members (
  id INTEGER NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clubId INTEGER NOT NULL,
  preference VARCHAR(100),
  signUpDate DATE,
  cancelDate DATE,
  pickup INTEGER,
  customerNumber INTEGER,
  firstName VARCHAR(255),
  lastName VARCHAR(255),
  email VARCHAR(255),
  city VARCHAR(100),
  state VARCHAR(50),
  zip VARCHAR(20),
  phone VARCHAR(50),
  PRIMARY KEY (id, organization_id),
  FOREIGN KEY (clubId, organization_id) REFERENCES wine_clubs(id, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_members_organization_id ON wine_club_members(organization_id);
CREATE INDEX IF NOT EXISTS idx_members_clubId ON wine_club_members(clubId);
CREATE INDEX IF NOT EXISTS idx_members_customerNumber ON wine_club_members(customerNumber);

-- Wine Club Monthly Report table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS club_member_monthly (
  clubName VARCHAR(255) NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  year INTEGER NOT NULL,
  month VARCHAR(20) NOT NULL,
  begining INTEGER,
  ending INTEGER,
  new INTEGER,
  switchFrom INTEGER,
  swithchTo INTEGER,
  canceled INTEGER,
  releases INTEGER,
  processedOrders INTEGER,
  shipped INTEGER,
  pickup INTEGER,
  PRIMARY KEY (clubName, organization_id, year, month)
);

CREATE INDEX IF NOT EXISTS idx_club_member_monthly_organization_id ON club_member_monthly(organization_id);

-- Sync error queue (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS sync_errors (
  id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  endpoint VARCHAR(255) NOT NULL,
  params TEXT,
  statusCode INTEGER,
  error TEXT NOT NULL,
  occurredAt TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_sync_errors_organization_id ON sync_errors(organization_id);
CREATE INDEX IF NOT EXISTS idx_sync_errors_time ON sync_errors(occurredAt);

-- Fact tables for reporting (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS fact_orders (
  order_id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  orderNumber INTEGER NOT NULL,
  order_date DATE NOT NULL,
  order_type VARCHAR(100),
  channel VARCHAR(100),
  customer_type VARCHAR(100),
  employee VARCHAR(255),
  customerNumber INTEGER,
  total DECIMAL(10, 2),
  tips DECIMAL(10, 2),
  tax DECIMAL(10, 2),
  subTotal DECIMAL(10, 2),
  orderSource VARCHAR(100),
  saleLocation VARCHAR(255),
  orderStatus VARCHAR(50),
  originalOrderSource VARCHAR(100),
  cashier VARCHAR(255),
  deliveryMethod VARCHAR(100),
  billCountry VARCHAR(50),
  billState VARCHAR(50),
  shipCountry VARCHAR(50),
  shipState VARCHAR(50),
  shipCounty VARCHAR(100),
  couponCode VARCHAR(100),
  appVersion VARCHAR(50),
  deviceName VARCHAR(255),
  UNIQUE(orderNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_orders_organization_id ON fact_orders(organization_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_date ON fact_orders(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_orders_channel ON fact_orders(channel);
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_type ON fact_orders(customer_type);
CREATE INDEX IF NOT EXISTS idx_fact_orders_employee ON fact_orders(employee);

-- Fact order items table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS fact_order_items (
  item_id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  orderNumber INTEGER NOT NULL,
  product_sku VARCHAR(255),
  product_title VARCHAR(255),
  product_type VARCHAR(100),
  product_category VARCHAR(100),
  qty INTEGER,
  unit_price DECIMAL(10, 2),
  extended_price DECIMAL(10, 2),
  revenue DECIMAL(10, 2),
  net_revenue DECIMAL(10, 2),
  product_brand VARCHAR(255),
  product_vintage VARCHAR(50),
  product_varietal VARCHAR(100),
  product_vendor VARCHAR(255),
  alcohol_level VARCHAR(50),
  is_sparkling_wine INTEGER DEFAULT 0,
  is_artificially_carbonated INTEGER DEFAULT 0,
  FOREIGN KEY (orderNumber, organization_id) REFERENCES fact_orders(orderNumber, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_fact_items_organization_id ON fact_order_items(organization_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_order ON fact_order_items(orderNumber);
CREATE INDEX IF NOT EXISTS idx_fact_items_sku ON fact_order_items(product_sku);

-- Dashboard views for saved dashboard configurations (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS dashboard_views (
  id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  user_id UUID REFERENCES users(id) ON DELETE SET NULL,
  name VARCHAR(255) NOT NULL,
  description TEXT,
  layout_json TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dashboard_views_organization_id ON dashboard_views(organization_id);
CREATE INDEX IF NOT EXISTS idx_dashboard_views_user_id ON dashboard_views(user_id);
CREATE INDEX IF NOT EXISTS idx_dashboard_views_name ON dashboard_views(name);

-- Widget permissions table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS widget_permissions (
  id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  widget_id VARCHAR(255) NOT NULL,
  allowed_roles TEXT,
  min_role VARCHAR(50),
  denied_roles TEXT,
  requires_field_access TEXT,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(organization_id, widget_id)
);

CREATE INDEX IF NOT EXISTS idx_widget_permissions_organization_id ON widget_permissions(organization_id);
CREATE INDEX IF NOT EXISTS idx_widget_permissions_widget ON widget_permissions(widget_id);

-- User roles table (organization-specific roles)
CREATE TABLE IF NOT EXISTS user_roles (
  id SERIAL PRIMARY KEY,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role VARCHAR(50) NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(organization_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_user_roles_organization_id ON user_roles(organization_id);
CREATE INDEX IF NOT EXISTS idx_user_roles_user_id ON user_roles(user_id);

-- Query cache table (with organization_id for multi-tenancy)
CREATE TABLE IF NOT EXISTS query_cache (
  cache_key VARCHAR(255) NOT NULL,
  organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  query_json TEXT NOT NULL,
  result_json TEXT NOT NULL,
  ttl_seconds INTEGER NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
  PRIMARY KEY (cache_key, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_query_cache_organization_id ON query_cache(organization_id);
CREATE INDEX IF NOT EXISTS idx_query_cache_expires ON query_cache(expires_at);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers to automatically update updated_at
CREATE TRIGGER update_organizations_updated_at BEFORE UPDATE ON organizations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_subscriptions_updated_at BEFORE UPDATE ON subscriptions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_dashboard_views_updated_at BEFORE UPDATE ON dashboard_views
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_widget_permissions_updated_at BEFORE UPDATE ON widget_permissions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();


