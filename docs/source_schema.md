# Source Schema: InsightRetail India

_Generated from `contracts/source_contracts.yaml`. Do not edit by hand._

## `customers`

One row per customer.

- **Grain:** customer
- **Primary key:** customer_id

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `customer_id` | string | no |  |
| `signup_date` | date | no |  |
| `city` | string | no |  |
| `state` | string | no |  |
| `region` | string | no | one of: North, South, East, West, Central |
| `city_tier` | string | no | one of: Tier 1, Tier 2, Tier 3 |
| `acquisition_channel` | string | no | one of: App, Website, Marketplace, Store |
| `loyalty_tier` | string | yes | one of: Bronze, Silver, Gold |

## `products`

One row per sellable SKU.

- **Grain:** product
- **Primary key:** product_id

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `product_id` | string | no |  |
| `sku` | string | no |  |
| `product_name` | string | no |  |
| `category` | string | no | one of: Electronics, Fashion, Grocery, Home & Kitchen, Beauty & Personal Care |
| `sub_category` | string | no |  |
| `brand` | string | no |  |
| `mrp` | float | no | >= 0 |
| `unit_cost` | float | no | >= 0 |

## `orders`

One row per order (header).

- **Grain:** order
- **Primary key:** order_id
- **FK:** `customer_id` → `customers.customer_id`

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `order_id` | string | no |  |
| `customer_id` | string | no |  |
| `order_ts` | datetime | no |  |
| `channel` | string | no | one of: App, Website, Marketplace, Store |
| `status` | string | no | one of: Delivered, Cancelled, Returned, In Transit |
| `payment_method` | string | no | one of: UPI, Card, COD, NetBanking, Wallet |
| `order_value` | float | no | >= 0 |
| `discount` | float | no | >= 0 |
| `shipping_fee` | float | no | >= 0 |

## `order_items`

One row per product line within an order.

- **Grain:** order line
- **Primary key:** order_id, product_id
- **FK:** `order_id` → `orders.order_id`
- **FK:** `product_id` → `products.product_id`

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `order_id` | string | no |  |
| `product_id` | string | no |  |
| `quantity` | int | no | >= 1 |
| `unit_price` | float | no | >= 0 |

## `deliveries`

One row per shipped order; fulfilment and return outcome.

- **Grain:** order
- **Primary key:** order_id
- **FK:** `order_id` → `orders.order_id`

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `order_id` | string | no |  |
| `promised_date` | date | no |  |
| `delivered_date` | date | yes |  |
| `courier` | string | no |  |
| `delivery_status` | string | no | one of: Delivered, Delayed, Failed, In Transit |
| `return_flag` | bool | no |  |
| `refund_amount` | float | no | >= 0 |

## `support_tickets`

One row per customer support interaction.

- **Grain:** ticket
- **Primary key:** ticket_id
- **FK:** `customer_id` → `customers.customer_id`
- **FK:** `order_id` → `orders.order_id`

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `ticket_id` | string | no |  |
| `order_id` | string | yes |  |
| `customer_id` | string | no |  |
| `created_ts` | datetime | no |  |
| `resolved_ts` | datetime | yes |  |
| `contact_channel` | string | no | one of: Phone, Chat, Email, Social |
| `issue_category` | string | no | one of: Delivery, Product Quality, Refund/Return, Payment, Pricing, App/Website, Customer Service, Other |
| `priority` | string | no | one of: Low, Medium, High |
| `status` | string | no | one of: Open, Resolved, Escalated |
| `csat_score` | int | yes | >= 1; <= 5 |
| `reopened_flag` | bool | no |  |
| `ticket_text` | string | yes |  |

## `feedback`

One row per piece of customer feedback (survey, review or social post).

- **Grain:** feedback item
- **Primary key:** feedback_id
- **FK:** `customer_id` → `customers.customer_id`
- **FK:** `order_id` → `orders.order_id`
- **FK:** `product_id` → `products.product_id`

| Field | Type | Nullable | Rules |
|---|---|---|---|
| `feedback_id` | string | no |  |
| `source` | string | no | one of: survey, review, social |
| `customer_id` | string | yes |  |
| `order_id` | string | yes |  |
| `product_id` | string | yes |  |
| `created_ts` | datetime | no |  |
| `rating` | int | yes | >= 1; <= 5 |
| `nps_score` | int | yes | >= 0; <= 10 |
| `feedback_text` | string | no |  |
| `language` | string | no | one of: en, hi, hinglish |
