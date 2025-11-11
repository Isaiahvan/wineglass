from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from .api_client import OrderPortClient


def get_customers(client: OrderPortClient, client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"clientId": client_id}
    if updated_after:
        params["updatedAfter"] = updated_after
    if updated_before:
        params["updatedBefore"] = updated_before
    resp = client.get("GetCustomers", params=params)
    return resp.json()


def get_customers_bulk(client: OrderPortClient, client_id: int) -> List[Dict[str, Any]]:
    params = {"clientId": client_id}
    resp = client.get("GetCustomersBulk", params=params)
    return resp.json()


def get_catalog(client: OrderPortClient, client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"clientId": client_id}
    if updated_after:
        params["updatedAfter"] = updated_after
    if updated_before:
        params["updatedBefore"] = updated_before
    resp = client.get("GetCatalog", params=params)
    return resp.json()


def get_reservations(client: OrderPortClient, client_id: int, start_date: Optional[str] = None, end_date: Optional[str] = None) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"clientId": client_id}
    if start_date:
        params["startDate"] = start_date
    if end_date:
        params["endDate"] = end_date
    resp = client.get("GetReservations", params=params)
    return resp.json()


def get_order_data(client: OrderPortClient, client_id: int, date_mm_dd_yyyy: str, order_number: Optional[int] = None) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"clientId": client_id, "Date": date_mm_dd_yyyy}
    if order_number is not None:
        params["orderNumber"] = order_number
    resp = client.get("GetOrderData", params=params)
    return resp.json()


def get_wine_clubs_and_members(client: OrderPortClient, client_id: int) -> List[Dict[str, Any]]:
    params = {"clientId": client_id}
    resp = client.get("GetWineClubsAndMembers", params=params)
    return resp.json()


def get_wine_club_member_by_month_report(client: OrderPortClient, client_id: int, year: int) -> List[Dict[str, Any]]:
    params = {"clientId": client_id, "year": year}
    # This report can take longer, use extended timeout
    resp = client.get("GetWineClubMemberByMonthReport", params=params, timeout=120)
    return resp.json()


# Normalization helpers (align API JSON to DB schema)

def normalize_customers(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize customer data - capture ALL available fields from API."""
    normalized: List[Dict[str, Any]] = []
    for row in items:
        # Start with standard fields
        customer_data = {
            "customerNumber": row.get("customerNumber"),
            "clientId": row.get("clientId"),
            "firstName": row.get("firstName"),
            "lastName": row.get("lastName"),
            "email": row.get("email"),
            "phone": row.get("phone"),
            "company": row.get("company"),
            "address": row.get("address"),
            "city": row.get("city"),
            "state": row.get("state"),
            "zipCode": row.get("zipCode"),
            "country": row.get("country"),
            "lastUpdatedDateTime": row.get("lastUpdatedDateTime"),
        }
        
        # Capture ALL other fields that might be in the API response
        # Common additional fields that might exist:
        additional_fields = [
            # Core identification fields
            "customerUuid", "name", "guid", "nodeId",
            # Name fields
            "middleName", "suffix", "prefix", "title",
            # Contact fields
            "phone2", "mobile", "fax", "website",
            # Address fields
            "address2", "addressLine2", "county", "province", "postalCode",
            # Date fields
            "birthDate", "dateOfBirth", "anniversary",
            # Customer classification
            "customerClass", "customerType", "customerStatus", "status",
            # Boolean flags
            "isProspect", "isGuest", "isOptOut", "isTextOnly", "receivesSMS",
            # Loyalty fields
            "loyaltyNumber", "loyaltyPoints", "loyaltyTier",
            # Marketing/Communication preferences
            "marketingOptIn", "emailOptIn", "smsOptIn", "phoneOptIn",
            # Notes and instructions
            "notes", "internalNotes", "specialInstructions",
            # Preferences
            "preferredContactMethod", "preferredLanguage",
            # Tax information
            "taxExempt", "taxExemptNumber", "taxId",
            # Financial fields
            "creditLimit", "paymentTerms", "paymentMethod",
            # Sales rep/account management
            "assignedSalesRep", "salesRepId", "accountManager",
            # Order history fields
            "createdDate", "createdDateTime", "firstOrderDate", "lastOrderDate",
            "totalOrders", "totalSpent", "averageOrderValue",
            # Wine club fields
            "wineClubMember", "wineClubName", "clubMembershipStatus",
            # Marketing attribution
            "referralSource", "howDidYouHear",
            # Preferences and restrictions
            "allergies", "dietaryRestrictions", "winePreferences",
            # Shipping/Billing addresses
            "shippingAddress", "billingAddress",
            "shippingAddress2", "billingAddress2",
            "shippingCity", "billingCity",
            "shippingState", "billingState",
            "shippingZip", "billingZip",
            "shippingCountry", "billingCountry",
            # Tags and categorization
            "tags", "categories", "groups", "relatedTags",
            # Custom fields
            "customFields", "attributes",
        ]
        
        # Add any additional fields that exist in the API response
        for field in additional_fields:
            if field in row:
                value = row[field]
                # Convert lists and dicts to JSON strings (including empty lists)
                if isinstance(value, (dict, list)):
                    customer_data[field] = json.dumps(value)
                elif value is not None:
                    customer_data[field] = value
        
        # Also capture any other unexpected fields (dynamic schema)
        for key, value in row.items():
            if key not in customer_data:
                # Only add if it's a simple type (string, number, boolean)
                if isinstance(value, (str, int, float, bool)) and value is not None:
                    customer_data[key] = value
                elif isinstance(value, (dict, list)):
                    # Store complex objects as JSON strings (including empty lists/dicts)
                    customer_data[key] = json.dumps(value)
        
        normalized.append(customer_data)
    return normalized


def normalize_catalog(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize catalog data - capture ALL available fields from API."""
    normalized: List[Dict[str, Any]] = []
    for row in items:
        image = row.get("image") or {}
        specs = row.get("specs") or []
        group_ids = row.get("groupIds") or []
        
        # Start with standard fields
        catalog_data = {
            "opsku": row.get("opsku"),
            "title": row.get("title"),
            "partNo": row.get("partNo"),
            "productType": row.get("productType"),
            "productSubType": row.get("productSubType"),
            "status": row.get("status"),
            "statusMessage": row.get("statusMessage"),
            "retailPrice": row.get("retailPrice"),
            "overview": row.get("overview"),
            "color": row.get("color"),
            "size": row.get("size"),
            "productPageUrl": row.get("productPageUrl"),
            # Image fields (extracted from image object)
            "imageThumb": image.get("thumb"),
            "imageLarge": image.get("large"),
            "imageOriginal": image.get("original"),
            # Specs and groups stored as JSON (for backward compatibility)
            "specs": json.dumps(specs) if specs else None,
            "groupIds": json.dumps(group_ids) if group_ids else None,
            "lastUpdatedDateTime": row.get("lastUpdatedDateTime"),
        }
        
        # Extract individual spec fields from specs array
        # Each spec has: {"key": "...", "title": "...", "text": "..."}
        # Create columns like specAlcohol, specVolume, specIsArtificiallyCarbonated, etc.
        if specs and isinstance(specs, list):
            for spec in specs:
                if isinstance(spec, dict):
                    spec_key = spec.get("key")
                    spec_text = spec.get("text")
                    if spec_key and spec_text is not None:
                        # Create column name: spec + key (e.g., specAlcohol, specVolume)
                        spec_column = f"spec{spec_key}"
                        catalog_data[spec_column] = spec_text
        
        # Capture any other unexpected fields (but exclude 'image' and 'specs' since we've extracted them)
        for key, value in row.items():
            if key not in catalog_data and key not in ["image", "specs"] and value is not None:
                if isinstance(value, (str, int, float, bool)):
                    catalog_data[key] = value
                elif isinstance(value, (dict, list)):
                    catalog_data[key] = json.dumps(value)
        
        normalized.append(catalog_data)
    return normalized


def normalize_orders_and_items(items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Normalize order data - capture ALL available fields from API."""
    orders: List[Dict[str, Any]] = []
    line_items: List[Dict[str, Any]] = []
    for row in items:
        # Get nested objects
        customer_info = row.get("customerInfo") or {}
        shipping_info = row.get("shippingInfo") or {}
        billing_info = row.get("billingInfo") or {}
        bill_address = row.get("billAddress") or {}
        ship_address = row.get("shipAddress") or {}
        tax_info = row.get("taxInfoField") or {}
        raw_payments = row.get("paymentsField")
        if raw_payments in (None, "", []):
            raw_payments = row.get("payments") or row.get("paymentDetails")
        payments = raw_payments
        
        # Extract payment information from paymentsField
        payment_method = None
        payment_type = None
        payment_amount = None
        payment_account = None
        
        payment_entries = []
        if payments:
            try:
                # Handle if paymentsField is a JSON string
                if isinstance(payments, str):
                    payments = json.loads(payments)
                
                # Handle if it's a list (take first payment)
                if isinstance(payments, list) and len(payments) > 0:
                    payment_entries = [p for p in payments if isinstance(p, (dict, list, str))]
                    payments = payments[0]
                
                # Extract payment fields
                if isinstance(payments, dict):
                    payment_method = payments.get('paymentMethod') or payments.get('method')
                    payment_type = payments.get('paymentType') or payments.get('type')
                    payment_amount = payments.get('amount') or payments.get('paymentAmount')
                    payment_account = payments.get('paymentAccount') or payments.get('account') or payments.get('accountNumber')
            except:
                pass
        else:
            payments = None
        
        # Also check top-level fields for payment info
        if not payment_method:
            payment_method = row.get("paymentMethod")
        if not payment_type:
            payment_type = row.get("paymentType")
        if not payment_amount:
            payment_amount = row.get("paymentAmount")
        if not payment_account:
            payment_account = row.get("paymentAccount")
        
        # Start with standard fields
        order_data = {
            "orderNumber": row.get("orderNumber"),
            "clientId": row.get("clientId"),
            "customerNumber": row.get("customerNumber"),
            "saleDate": row.get("saleDate"),
            "releaseDate": row.get("releaseDate"),
            "saleLocation": row.get("saleLocation"),
            "orderSource": row.get("orderSource"),
            "customerClass": row.get("customerClass"),
            "totalTax": row.get("totalTax"),
            "subTotal": row.get("subTotal"),
            "totalCost": row.get("totalCost"),
            "totalTips": row.get("totalTips") or row.get("tips") or 0.0,
            "totalDiscount": row.get("totalDiscount"),
            "totalShipAndHandlingCost": row.get("totalShipAndHandlingCost"),
            "giftCardDeposit": row.get("giftCardDeposit"),
            "wasEdited": 1 if row.get("wasEdited") else 0,
            # Employee/associate
            "saleRep": row.get("saleRep") or row.get("employee") or row.get("associate") or row.get("salesRep"),
            # Billing info (from billAddress or billingInfo)
            "billFirstName": bill_address.get("firstName") or billing_info.get("firstName"),
            "billLastName": bill_address.get("lastName") or billing_info.get("lastName"),
            "billCompany": bill_address.get("company") or billing_info.get("company"),
            "billAddress1": bill_address.get("address1") or billing_info.get("address1"),
            "billAddress2": bill_address.get("address2") or billing_info.get("address2"),
            "billCity": bill_address.get("city") or billing_info.get("city"),
            "billState": bill_address.get("state") or billing_info.get("state") or row.get("billState"),
            "billZipCode": bill_address.get("zipCode") or billing_info.get("zipCode"),
            "billCountry": bill_address.get("country") or billing_info.get("country") or customer_info.get("country") or row.get("billCountry"),
            "billEmail": bill_address.get("email") or billing_info.get("email"),
            "billPhone": bill_address.get("phone") or billing_info.get("phone"),
            "billBirthDate": bill_address.get("birthDate") or billing_info.get("birthDate"),
            # Shipping info (from shipAddress or shippingInfo)
            "shipFirstName": ship_address.get("firstName") or shipping_info.get("shipFirstName"),
            "shipLastName": ship_address.get("lastName") or shipping_info.get("shipLastName"),
            "shipCompany": ship_address.get("company") or shipping_info.get("shipCompany"),
            "shipAddress1": ship_address.get("address1") or shipping_info.get("shipAddress1"),
            "shipAddress2": ship_address.get("address2") or shipping_info.get("shipAddress2"),
            "shipCity": ship_address.get("city") or shipping_info.get("shipCity"),
            "shipState": ship_address.get("state") or shipping_info.get("shipState") or row.get("shipState"),
            "shipZipCode": ship_address.get("zipCode") or shipping_info.get("shipZip"),
            "shipCountry": ship_address.get("country") or shipping_info.get("shipCountry") or row.get("shipCountry"),
            "shipEmail": ship_address.get("email") or shipping_info.get("shipEmail"),
            "shipPhone": ship_address.get("phone") or shipping_info.get("shipPhone"),
            "shipDate": shipping_info.get("shipDate"),
            "trackingNo": shipping_info.get("trackingNo"),
            "shipCounty": shipping_info.get("county") or tax_info.get("countyReportingCode") or row.get("shipCounty"),
            # Tax info
            "taxShipping": 1 if tax_info.get("taxShipping") else 0,
            "taxHandling": 1 if tax_info.get("taxHandling") else 0,
            "stateAbbrev": tax_info.get("stateAbbrev"),
            "taxZipCode": tax_info.get("zipCode"),
            "cityReportingCode": tax_info.get("cityReportingCode"),
            "countyReportingCode": tax_info.get("countyReportingCode"),
            # Order details
            "orderStatus": row.get("orderStatus") or row.get("status"),
            "originalOrderSource": row.get("originalOrderSource") or row.get("originalSource"),
            "cashier": row.get("cashier") or row.get("cashierName"),
            "deliveryMethod": row.get("deliveryMethod") or row.get("shippingMethod"),
            "couponCode": row.get("couponCode") or row.get("coupon"),
            "taxExempt": 1 if row.get("taxExempt") else 0,
            # App/Device info
            "appVersion": row.get("appVersion") or row.get("version"),
            "deviceName": row.get("deviceName") or row.get("device"),
            # Payment information
            "paymentMethod": payment_method,
            "paymentType": payment_type,
            "paymentAmount": payment_amount,
            "paymentAccount": payment_account,
            # Store paymentsField as JSON for detailed payment info
            "paymentsField": json.dumps(raw_payments) if isinstance(raw_payments, (dict, list)) else (raw_payments if isinstance(raw_payments, str) else json.dumps(payment_entries) if payment_entries else None),
        }
        
        # Capture ALL other fields that might be in the API response
        # Also capture any other unexpected fields (dynamic schema)
        for key, value in row.items():
            if key not in order_data and value is not None:
                # Skip nested objects (we've already extracted them)
                if isinstance(value, dict) and key not in ["customerInfo", "shippingInfo", "billingInfo", "billAddress", "shipAddress", "taxInfoField", "paymentsField"]:
                    # Store complex objects as JSON strings
                    order_data[key] = json.dumps(value)
                elif isinstance(value, list):
                    # Store lists as JSON strings
                    order_data[key] = json.dumps(value)
                elif isinstance(value, (str, int, float, bool)):
                    order_data[key] = value
        
        orders.append(order_data)
        
        for li in row.get("lineItems") or []:
            # Check if product is sparkling wine or artificially carbonated
            product_type_lower = (li.get("productType") or "").lower()
            product_category_lower = (li.get("productCategory") or "").lower()
            product_title_lower = (li.get("productTitle") or "").lower()
            is_sparkling = (
                1 if any(term in product_type_lower or term in product_category_lower or term in product_title_lower
                         for term in ["sparkling", "champagne", "prosecco", "cava"]) else 0
            )
            is_carbonated = (
                1 if any(term in product_type_lower or term in product_category_lower or term in product_title_lower
                         for term in ["carbonated", "soda", "fizzy"]) else 0
            )
            
            # Start with standard line item fields
            item_data = {
                "orderNumber": row.get("orderNumber"),
                "productType": li.get("productType"),
                "productCategory": li.get("productCategory"),
                "productTitle": li.get("productTitle"),
                "oPSKU": li.get("oPSKU"),
                "qty": li.get("qty"),
                "unitPrice": li.get("unitPrice"),
                "totalDiscount": li.get("totalDiscount"),
                "taxableAmount": li.get("taxableAmount"),
                "salesTaxRate": li.get("salesTaxRate"),
                "productSalesTax": li.get("productSalesTax"),
                "revenue": li.get("revenue"),
                "netRevenue": li.get("netRevenue"),
                "extendedCost": li.get("extendedCost"),
                "cogs": li.get("cogs"),
                # Product fields
                "productBrand": li.get("productBrand") or li.get("brand"),
                "productVintage": li.get("productVintage") or li.get("vintage"),
                "productVarietal": li.get("productVarietal") or li.get("varietal"),
                "productVendor": li.get("productVendor") or li.get("vendor"),
                "alcoholLevel": li.get("alcoholLevel") or li.get("alcohol") or li.get("abv"),
                "isSparklingWine": is_sparkling,
                "isArtificiallyCarbonated": is_carbonated,
            }
            
            # Capture any other fields from line item
            for key, value in li.items():
                if key not in item_data and value is not None:
                    if isinstance(value, (str, int, float, bool)):
                        item_data[key] = value
                    elif isinstance(value, (dict, list)):
                        item_data[key] = json.dumps(value)
            
            line_items.append(item_data)
    return orders, line_items


def normalize_reservations(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize reservation data - capture ALL available fields from API."""
    normalized: List[Dict[str, Any]] = []
    for row in items:
        items_list = row.get("items") or []
        tables = row.get("tables") or ""
        table_id = row.get("tableId") or ""
        
        # Start with standard fields
        reservation_data = {
            "id": row.get("id"),
            "clientId": row.get("clientId"),
            "start": row.get("start"),
            "end": row.get("end"),
            "email": row.get("email"),
            "customerNumber": row.get("customerNumber"),
            "firstName": row.get("firstName"),
            "lastName": row.get("lastName"),
            "occupants": row.get("occupants"),
            "status": row.get("status"),
            "phone": row.get("phone"),
            "locationUuid": row.get("locationUuid"),
            "tastingRoomName": row.get("tastingRoomName"),
            "areaId": row.get("areaId"),
            "areaName": row.get("areaName"),
            "reservationArea": row.get("reservationArea"),
            "action": row.get("action"),
            "notes": row.get("notes"),
            "orderNumber": row.get("orderNumber"),
            "title": row.get("title"),
            "requestDate": row.get("requestDate"),
            "tables": tables,
            "tableId": table_id,
            "elapsedMinutes": row.get("elapsedMinutes"),
            # Items stored as JSON
            "items": json.dumps(items_list) if items_list else None,
        }
        
        # Capture any other unexpected fields
        for key, value in row.items():
            if key not in reservation_data and value is not None:
                if isinstance(value, (str, int, float, bool)):
                    reservation_data[key] = value
                elif isinstance(value, (dict, list)):
                    reservation_data[key] = json.dumps(value)
        
        normalized.append(reservation_data)
    return normalized


def normalize_wine_clubs_and_members(items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Normalize wine club data - capture ALL available fields from API."""
    clubs: List[Dict[str, Any]] = []
    members: List[Dict[str, Any]] = []
    for club in items:
        club_id = club.get("id")
        
        # Club data - capture all fields
        club_data = {
            "id": club_id,
            "clubName": club.get("clubName"),
            "buildShipmentMode": club.get("buildShipmentMode"),
            "description": club.get("description"),
        }
        
        # Capture any other club fields
        for key, value in club.items():
            if key not in club_data and key != "members" and value is not None:
                if isinstance(value, (str, int, float, bool)):
                    club_data[key] = value
                elif isinstance(value, (dict, list)):
                    club_data[key] = json.dumps(value)
        
        clubs.append(club_data)
        
        # Member data - capture all fields
        for m in club.get("members") or []:
            ci = m.get("customerInfo") or {}
            
            # Start with standard member fields
            member_data = {
                "id": m.get("id"),
                "clubId": club_id,
                "preference": m.get("preference"),
                "signUpDate": m.get("signUpDate"),
                "cancelDate": m.get("cancelDate"),
                "onHoldUntil": m.get("onHoldUntil"),
                "expiration": m.get("expiration"),
                "pickup": 1 if m.get("pickup") else 0,
                "associate": m.get("associate"),
                "signUpSource": m.get("signUpSource"),
                # Customer info fields
                "customerNumber": ci.get("customerNumber"),
                "firstName": ci.get("firstName"),
                "lastName": ci.get("lastName"),
                "email": ci.get("email"),
                "address1": ci.get("address1"),
                "address2": ci.get("address2"),
                "city": ci.get("city"),
                "state": ci.get("state"),
                "zip": ci.get("zip"),
                "country": ci.get("country"),
                "phone": ci.get("phone"),
            }
            
            # Capture any other member fields
            for key, value in m.items():
                if key not in member_data and key != "customerInfo" and value is not None:
                    if isinstance(value, (str, int, float, bool)):
                        member_data[key] = value
                    elif isinstance(value, (dict, list)):
                        member_data[key] = json.dumps(value)
            
            members.append(member_data)
    return clubs, members



