# Data Catalog: Customers Table

## Overview
The `customers` table is the master record of all registered users.
**Row count:** ~5,000 | **Primary key:** customer_id

## Column Definitions

### ltv_score
- **Type:** REAL (0.0 – 1.0)
- **Description:** Predicted Lifetime Value score. Higher = more expected revenue.
- **Calculation:** Gradient-boosted regression model using total orders, average order value, recency, category affinity, discount sensitivity, return rate.
- **Refresh:** Nightly batch job.

### churn_score
- **Type:** REAL (0.0 – 1.0)
- **Description:** Predicted probability the customer will stop purchasing in the next 30 days.
- **Calculation:** Logistic regression on days since last order, order frequency decline, session activity, email engagement.
- **Threshold:** churn_score > 0.7 triggers re-engagement emails.

### segment
Values: **VIP** (top 5% LTV), **Regular** (active, 2–8 orders/year), **New** (<30 days), **At-Risk** (60–120 days inactive, churn>0.6), **Churned** (120+ days inactive).

## Common Queries
```sql
-- High-value at-risk customers
SELECT customer_id, first_name, ltv_score, churn_score
FROM customers WHERE segment = 'At-Risk' AND ltv_score > 0.7
ORDER BY churn_score DESC;
```
