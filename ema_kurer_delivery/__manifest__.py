{
    "name": "EMA Kurer Delivery",
    "version": "18.0.1.0.0",
    "category": "Inventory/Delivery",
    "summary": "EMA Kurer evening parcel delivery for Danish webshops on Odoo 18 and 19",
    "description": """
EMA Kurer evening delivery (18:15–22:30) for Zealand addresses.
The merchant enters an API key from portal.emakurer.dk. Checkout uses the
shop's DKK price and Danish cut-off. Validating a delivery creates the parcel,
stores the tracking number and attaches the PDF label.
    """,
    "author": "EMA Kurer ApS",
    "website": "https://emakurer.dk",
    "license": "LGPL-3",
    "depends": ["delivery", "stock_delivery"],
    "data": [
        "security/ir.model.access.csv",
        "views/delivery_carrier_views.xml",
        "views/stock_picking_views.xml",
        "data/delivery_data.xml",
    ],
    "images": ["static/description/icon.png"],
    "installable": True,
    "application": False,
    "auto_install": False,
}
