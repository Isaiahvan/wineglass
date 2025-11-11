-- SQLite schema (for backward compatibility and development)
-- Note: For production, use schema_postgresql.sql with PostgreSQL

PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);

-- Organizations table (multi-tenancy root)
CREATE TABLE IF NOT EXISTS organizations (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  stripe_customer_id TEXT UNIQUE,
  stripe_subscription_id TEXT UNIQUE,
  plan_tier TEXT NOT NULL DEFAULT 'free',
  orderport_client_id INTEGER,
  orderport_api_key_encrypted TEXT,
  orderport_api_token_encrypted TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  is_active INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_organizations_stripe_customer ON organizations(stripe_customer_id);
CREATE INDEX IF NOT EXISTS idx_organizations_stripe_subscription ON organizations(stripe_subscription_id);
CREATE INDEX IF NOT EXISTS idx_organizations_plan_tier ON organizations(plan_tier);

-- Users table
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  role TEXT NOT NULL DEFAULT 'viewer',
  first_name TEXT,
  last_name TEXT,
  is_email_verified INTEGER NOT NULL DEFAULT 0,
  email_verification_token TEXT,
  password_reset_token TEXT,
  password_reset_expires_at TEXT,
  last_login_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  is_active INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_organization_id ON users(organization_id);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- Sessions table for user authentication
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  last_accessed_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_token ON sessions(token);
CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at);

-- Subscriptions table for Stripe billing
CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  stripe_subscription_id TEXT NOT NULL UNIQUE,
  plan_tier TEXT NOT NULL,
  status TEXT NOT NULL,
  current_period_start TEXT NOT NULL,
  current_period_end TEXT NOT NULL,
  cancel_at_period_end INTEGER NOT NULL DEFAULT 0,
  canceled_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_subscriptions_organization_id ON subscriptions(organization_id);
CREATE INDEX IF NOT EXISTS idx_subscriptions_stripe_subscription_id ON subscriptions(stripe_subscription_id);
CREATE INDEX IF NOT EXISTS idx_subscriptions_status ON subscriptions(status);

-- Payment history table
CREATE TABLE IF NOT EXISTS payment_history (
  id TEXT PRIMARY KEY,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  stripe_payment_intent_id TEXT UNIQUE,
  stripe_invoice_id TEXT,
  amount REAL NOT NULL,
  currency TEXT NOT NULL DEFAULT 'usd',
  status TEXT NOT NULL,
  description TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_payment_history_organization_id ON payment_history(organization_id);
CREATE INDEX IF NOT EXISTS idx_payment_history_stripe_payment_intent_id ON payment_history(stripe_payment_intent_id);
CREATE INDEX IF NOT EXISTS idx_payment_history_created_at ON payment_history(created_at);

-- Minimal tables to allow boot; will be expanded in db-schema task
CREATE TABLE IF NOT EXISTS customers (
  customerNumber INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  firstName TEXT,
  lastName TEXT,
  email TEXT,
  phone TEXT,
  company TEXT,
  address TEXT,
  city TEXT,
  state TEXT,
  zipCode TEXT,
  country TEXT,
  lastUpdatedDateTime TEXT,
  PRIMARY KEY (customerNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_customers_organization_id ON customers(organization_id);
CREATE INDEX IF NOT EXISTS idx_customers_email ON customers(email);
CREATE INDEX IF NOT EXISTS idx_customers_clientId ON customers(clientId);

-- Catalog
CREATE TABLE IF NOT EXISTS catalog (
  opsku TEXT NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  title TEXT,
  partNo TEXT,
  productType TEXT,
  productSubType TEXT,
  status TEXT,
  retailPrice REAL,
  overview TEXT,
  imageThumb TEXT,
  imageLarge TEXT,
  imageOriginal TEXT,
  lastUpdatedDateTime TEXT,
  PRIMARY KEY (opsku, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_catalog_organization_id ON catalog(organization_id);
CREATE INDEX IF NOT EXISTS idx_catalog_productType ON catalog(productType);

-- Orders and line items
CREATE TABLE IF NOT EXISTS orders (
  orderNumber INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  customerNumber INTEGER,
  saleDate TEXT,
  saleLocation TEXT,
  orderSource TEXT,
  customerClass TEXT,
  totalTax REAL,
  subTotal REAL,
  totalCost REAL,
  orderStatus TEXT,
  originalOrderSource TEXT,
  cashier TEXT,
  deliveryMethod TEXT,
  billCountry TEXT,
  billState TEXT,
  shipCountry TEXT,
  shipState TEXT,
  shipCounty TEXT,
  couponCode TEXT,
  appVersion TEXT,
  deviceName TEXT,
  PRIMARY KEY (orderNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_orders_organization_id ON orders(organization_id);
CREATE INDEX IF NOT EXISTS idx_orders_saleDate ON orders(saleDate);
CREATE INDEX IF NOT EXISTS idx_orders_customerNumber ON orders(customerNumber);
CREATE INDEX IF NOT EXISTS idx_orders_clientId ON orders(clientId);

CREATE TABLE IF NOT EXISTS order_line_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  orderNumber INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  productType TEXT,
  productCategory TEXT,
  productTitle TEXT,
  oPSKU TEXT,
  qty INTEGER,
  unitPrice REAL,
  totalDiscount REAL,
  taxableAmount REAL,
  salesTaxRate REAL,
  productSalesTax REAL,
  revenue REAL,
  netRevenue REAL,
  productBrand TEXT,
  productVintage TEXT,
  productVarietal TEXT,
  productVendor TEXT,
  alcoholLevel TEXT,
  isSparklingWine INTEGER DEFAULT 0,
  isArtificiallyCarbonated INTEGER DEFAULT 0,
  FOREIGN KEY(orderNumber, organization_id) REFERENCES orders(orderNumber, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_items_organization_id ON order_line_items(organization_id);
CREATE INDEX IF NOT EXISTS idx_items_orderNumber ON order_line_items(orderNumber);
CREATE INDEX IF NOT EXISTS idx_items_oPSKU ON order_line_items(oPSKU);

-- Reservations
CREATE TABLE IF NOT EXISTS reservations (
  id INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  start TEXT,
  end TEXT,
  email TEXT,
  customerNumber INTEGER,
  firstName TEXT,
  lastName TEXT,
  occupants INTEGER,
  status TEXT,
  phone TEXT,
  locationUuid TEXT,
  tastingRoomName TEXT,
  areaId INTEGER,
  areaName TEXT,
  PRIMARY KEY (id, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_reservations_organization_id ON reservations(organization_id);
CREATE INDEX IF NOT EXISTS idx_reservations_start ON reservations(start);
CREATE INDEX IF NOT EXISTS idx_reservations_customerNumber ON reservations(customerNumber);

-- Wine clubs and members
CREATE TABLE IF NOT EXISTS wine_clubs (
  id INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clubName TEXT,
  buildShipmentMode TEXT,
  description TEXT,
  PRIMARY KEY (id, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_wine_clubs_organization_id ON wine_clubs(organization_id);

CREATE TABLE IF NOT EXISTS wine_club_members (
  id INTEGER NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clubId INTEGER NOT NULL,
  preference TEXT,
  signUpDate TEXT,
  cancelDate TEXT,
  pickup INTEGER,
  customerNumber INTEGER,
  firstName TEXT,
  lastName TEXT,
  email TEXT,
  city TEXT,
  state TEXT,
  zip TEXT,
  phone TEXT,
  PRIMARY KEY (id, organization_id),
  FOREIGN KEY(clubId, organization_id) REFERENCES wine_clubs(id, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_members_organization_id ON wine_club_members(organization_id);
CREATE INDEX IF NOT EXISTS idx_members_clubId ON wine_club_members(clubId);
CREATE INDEX IF NOT EXISTS idx_members_customerNumber ON wine_club_members(customerNumber);

-- Wine Club Monthly Report
CREATE TABLE IF NOT EXISTS club_member_monthly (
  clubName TEXT NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  clientId INTEGER,
  year INTEGER NOT NULL,
  month TEXT NOT NULL,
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

-- Sync error queue
CREATE TABLE IF NOT EXISTS sync_errors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT REFERENCES organizations(id) ON DELETE CASCADE,
  endpoint TEXT NOT NULL,
  params TEXT,
  statusCode INTEGER,
  error TEXT NOT NULL,
  occurredAt TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_sync_errors_organization_id ON sync_errors(organization_id);
CREATE INDEX IF NOT EXISTS idx_sync_errors_time ON sync_errors(occurredAt);

-- Fact tables for reporting
CREATE TABLE IF NOT EXISTS fact_orders (
  order_id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  orderNumber INTEGER NOT NULL,
  order_date DATE NOT NULL,
  order_type TEXT,
  channel TEXT,
  customer_type TEXT,
  employee TEXT,
  customerNumber INTEGER,
  total REAL,
  tips REAL,
  tax REAL,
  subTotal REAL,
  orderSource TEXT,
  saleLocation TEXT,
  orderStatus TEXT,
  originalOrderSource TEXT,
  cashier TEXT,
  deliveryMethod TEXT,
  billCountry TEXT,
  billState TEXT,
  shipCountry TEXT,
  shipState TEXT,
  shipCounty TEXT,
  couponCode TEXT,
  appVersion TEXT,
  deviceName TEXT,
  UNIQUE(orderNumber, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_orders_organization_id ON fact_orders(organization_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_date ON fact_orders(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_orders_channel ON fact_orders(channel);
CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_type ON fact_orders(customer_type);
CREATE INDEX IF NOT EXISTS idx_fact_orders_employee ON fact_orders(employee);

CREATE TABLE IF NOT EXISTS fact_order_items (
  item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  orderNumber INTEGER NOT NULL,
  product_sku TEXT,
  product_title TEXT,
  product_type TEXT,
  product_category TEXT,
  qty INTEGER,
  unit_price REAL,
  extended_price REAL,
  revenue REAL,
  net_revenue REAL,
  product_brand TEXT,
  product_vintage TEXT,
  product_varietal TEXT,
  product_vendor TEXT,
  alcohol_level TEXT,
  is_sparkling_wine INTEGER DEFAULT 0,
  is_artificially_carbonated INTEGER DEFAULT 0,
  FOREIGN KEY(orderNumber, organization_id) REFERENCES fact_orders(orderNumber, organization_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_fact_items_organization_id ON fact_order_items(organization_id);
CREATE INDEX IF NOT EXISTS idx_fact_items_order ON fact_order_items(orderNumber);
CREATE INDEX IF NOT EXISTS idx_fact_items_sku ON fact_order_items(product_sku);

-- Dashboard views for saved dashboard configurations
CREATE TABLE IF NOT EXISTS dashboard_views (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  description TEXT,
  layout_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_dashboard_views_organization_id ON dashboard_views(organization_id);
CREATE INDEX IF NOT EXISTS idx_dashboard_views_user_id ON dashboard_views(user_id);
CREATE INDEX IF NOT EXISTS idx_dashboard_views_name ON dashboard_views(name);

-- Widget permissions table
CREATE TABLE IF NOT EXISTS widget_permissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  widget_id TEXT NOT NULL,
  allowed_roles TEXT,
  min_role TEXT,
  denied_roles TEXT,
  requires_field_access TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(organization_id, widget_id)
);

CREATE INDEX IF NOT EXISTS idx_widget_permissions_organization_id ON widget_permissions(organization_id);
CREATE INDEX IF NOT EXISTS idx_widget_permissions_widget ON widget_permissions(widget_id);

-- User roles table (organization-specific roles)
CREATE TABLE IF NOT EXISTS user_roles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(organization_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_user_roles_organization_id ON user_roles(organization_id);
CREATE INDEX IF NOT EXISTS idx_user_roles_user_id ON user_roles(user_id);

-- Query cache table
CREATE TABLE IF NOT EXISTS query_cache (
  cache_key TEXT NOT NULL,
  organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  query_json TEXT NOT NULL,
  result_json TEXT NOT NULL,
  ttl_seconds INTEGER NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  expires_at TEXT NOT NULL,
  PRIMARY KEY (cache_key, organization_id)
);

CREATE INDEX IF NOT EXISTS idx_query_cache_organization_id ON query_cache(organization_id);
CREATE INDEX IF NOT EXISTS idx_query_cache_expires ON query_cache(expires_at);
