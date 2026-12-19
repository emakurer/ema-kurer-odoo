# Odoo test loader imports TransactionCase modules from this package.
# Pure unit tests are discovered by unittest/pytest without importing Odoo.

try:
    from odoo.tests import TransactionCase  # noqa: F401
except ImportError:
    TransactionCase = None

if TransactionCase is not None:
    from . import test_delivery_carrier
