# EMA Kurer Delivery for Odoo 18 and 19

Odoo delivery carrier module for **EMA Kurer** evening parcel delivery on Zealand.
A Danish webshop or warehouse installs the addon, enters its own API key from
[portal.emakurer.dk](https://portal.emakurer.dk), and offers evening delivery
(18:15–22:30) without a third-party shipping hub.

Author: EMA Kurer ApS  
Website: [https://emakurer.dk](https://emakurer.dk)  
Support: [kontakt@emakurer.dk](mailto:kontakt@emakurer.dk)

## What the module does

- Adds provider **EMA Kurer** on Inventory → Configuration → Delivery Methods.
- Quotes a merchant-configured DKK price (default **49.00**) for Danish Zealand
  postcodes, using the same coverage list as the Shopify and WooCommerce
  integrations.
- Respects the shop cut-off in **Europe/Copenhagen** (default **15:00**). After
  cut-off, and on Saturday or Sunday, checkout names the next weekday evening.
- Creates the parcel when the delivery is validated, stores the tracking number,
  and attaches the PDF label to the transfer.
- Cancels a parcel that is still `CREATED`, `LABEL_GENERATED` or `READY_FOR_PICKUP`.

Dry parcels only. Maximum weight is 11 kg, matching the customer API.

## Get an API key

1. Sign in at [https://portal.emakurer.dk](https://portal.emakurer.dk).
2. Open **Opsætning & Vejledning**.
3. Create a webshop API key. The key is shown once. A test key starts with
   `ema_test_`. A live key starts with `ema_live_`.

The customer API must be enabled on the EMA side (`FEATURE_CUSTOMER_API_V1`).
If it is off, `/api/v1/*` returns HTTP 404.

## Install on Odoo.sh

1. Copy `integrations/odoo/ema_kurer_delivery` into the Odoo.sh repository
   addons path (or add this repository as a submodule and point the addons path
   at `integrations/odoo`).
2. For an Odoo 19 branch, set `"version"` in `__manifest__.py` to `19.0.1.0.0`.
   The Python and XML are written for both 18.0 and 19.0.
3. Push the branch. In Odoo.sh, update the apps list and install **EMA Kurer Delivery**.
4. Open the delivery method **EMA Kurer – levering i aften**, paste the API key,
   set price and cut-off, then use **Test connection**.

## Install on self-hosted Odoo 18 or 19

```bash
# Example: copy the addon next to the other extra addons
cp -a integrations/odoo/ema_kurer_delivery /opt/odoo/custom-addons/
```

Add that directory to `addons_path`, restart Odoo, update the apps list, and
install **EMA Kurer Delivery**.

Dependencies: `delivery` and `stock_delivery` (Inventory + Sales Delivery).
Website Sale is optional. ERP-only databases can create the shipment from the
delivery order.

## Configure

| Field | Default | Meaning |
| --- | --- | --- |
| API key | empty | `X-EMA-API-Key` from the portal. Stored with the password widget. |
| API URL | `https://api.emakurer.dk` | Host only. `/api/v1` is added by the client. |
| Price | `49.0` | Checkout price in DKK. |
| Cut-off | `15:00` | Danish local time. |

Restrict the API key field to Settings administrators.

## Coverage

Accepted Danish postcodes: **1000–3699** and **4000–4799**, except:

- Bornholm **3700–3799**
- Ferry islands **4244**, **4245**, **4305**, **4592**

A Zealand postcode still needs an active EMA hub. The API then returns HTTP 422
`NO_HUB_COVERAGE` or `HUB_NOT_ACTIVE`.

## Live EMA API endpoints used

Base: `https://api.emakurer.dk/api/v1`  
Auth header: `X-EMA-API-Key`

| Method | Path | Use |
| --- | --- | --- |
| `GET` | `/health` | Test connection |
| `POST` | `/parcels` | Create shipment |
| `GET` | `/parcels/{trackingNumber}` | Refresh tracking URL |
| `GET` | `/parcels/{trackingNumber}/label.pdf` | Attach PDF label |
| `POST` | `/parcels/{trackingNumber}/cancel` | Cancel before pickup |

Create body fields: `orderReference`, `recipientName`, `recipientPhone`,
`recipientEmail`, `recipientCompany`, `deliveryAddress`, `deliveryAddress2`,
`deliveryCity`, `deliveryPostal`, `serviceType` (`SAME_DAY_EVENING`),
`source` (`api_v1`), optional `weightKg` (greater than 0 and at most 11).

The API stores `source` as `api_v1`, `woocommerce` or `shopify`. This module
sends `api_v1`.

The tracking URL is `parcel.trackingUrl` from the create response, on
`https://portal.emakurer.dk/track/{publicTrackingToken}`.

## Tests

Pure Python tests do not need an Odoo database:

```bash
python3 -m unittest discover -s integrations/odoo/ema_kurer_delivery/tests -p "test_*.py"
```

Odoo `TransactionCase` tests in `tests/test_delivery_carrier.py` run only when
Odoo is importable (`odoo-bin -i ema_kurer_delivery --test-enable`).

## Odoo 18 and 19

The carrier implements `ema_kurer_rate_shipment`, `ema_kurer_send_shipping`,
`ema_kurer_get_tracking_link` and `ema_kurer_cancel_shipment`, and overrides
`_compute_can_generate_return`. Views use `list` and `invisible=` expressions
that both series accept. Odoo 19 still dispatches on `delivery_type`.
