# Data Catalog: Orders & Business Glossary

## Orders Table
**Row count:** ~20,000 | **Primary key:** order_id

### Status values
- `pending` — awaiting payment
- `shipped` — dispatched
- `completed` — delivered
- `cancelled` — cancelled before shipment
- `refunded` — post-delivery refund

### Key columns
- `total_amount` — gross order value (before discount)
- `discount_amount` — discount applied
- Net revenue = total_amount - discount_amount

## Business Metrics

### GMV (Gross Merchandise Value)
SUM(orders.total_amount) WHERE status != 'cancelled'

### Net Revenue
SUM(total_amount - discount_amount) WHERE status = 'completed'

### AOV (Average Order Value)
AVG(total_amount - discount_amount) for completed orders

### margin_pct
Generated column in products table: ROUND((price - cost) / price * 100, 2)
Cannot be inserted or updated directly — computed automatically.

## Events Funnel
The `events` table tracks: page_view → product_view → search → add_to_cart → checkout_start → purchase
Conversion Rate = COUNT(purchase) / COUNT(DISTINCT session_id)
Cart Abandonment = 1 - (purchases / add_to_carts)
