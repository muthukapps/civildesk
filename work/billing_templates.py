"""
Starting billing templates from the client spec (CivilDesk_WorkLayer_FinalSpec.md
§2). These only seed a new BillingBlock's columns — per §4 of the spec, columns
are fully editable (rename/add/remove, except S.No) after creation. Not stored
in the DB as configurable objects; the client spec treats them as fixed
starting points, not an admin-managed catalog.
"""

WORKER_TEMPLATES = {
    'Standard Labour': {
        'columns': ['S.No', 'Date', 'Details', 'Sqft', 'Sqft Rate', 'Pay Rate', 'Amount', 'Remarks'],
        'amount_column': 'Amount',
    },
    'Electrical Labour': {
        'columns': ['S.No', 'Date', 'Details', 'Nos', 'Price', 'Pay Rate', 'Amount', 'Remarks'],
        'amount_column': 'Amount',
    },
}

MATERIAL_TEMPLATES = {
    'Standard Material': {
        'columns': ['S.No', 'Date', 'Details', 'Qty', 'Units', 'Price', 'Total', 'Supplier', 'Payment', 'Remarks'],
        'amount_column': 'Total',
    },
    'Electrical Material': {
        'columns': ['S.No', 'Details', 'Nos', 'Price', 'Total', 'Supplier', 'Payment', 'Remarks'],
        'amount_column': 'Total',
    },
    'Carpenter Material': {
        'columns': ['S.No', 'Details', 'Size', 'Height', 'Nos', 'Qty', 'Units', 'Amount', 'Total'],
        'amount_column': 'Total',
    },
    'Tiles / ACP Material': {
        'columns': ['S.No', 'Detail', 'No', 'Sqft', 'Price', 'Total', 'Supplier', 'Payment', 'Remarks'],
        'amount_column': 'Total',
    },
    'Glass Material': {
        'columns': ['S.No', 'Date', 'Details', 'Nos', 'Sqft', 'Price', 'Total', 'Supplier', 'Payment', 'Remarks'],
        'amount_column': 'Total',
    },
    'Painting Material': {
        'columns': ['S.No', 'Date', 'Details', 'Qty', 'Units', 'Price', 'Total', 'Supplier', 'Payment', 'Remarks'],
        'amount_column': 'Total',
    },
}

TEMPLATES_BY_TYPE = {
    'worker': WORKER_TEMPLATES,
    'material': MATERIAL_TEMPLATES,
}


def get_template_choices(block_type):
    return list(TEMPLATES_BY_TYPE.get(block_type, {}).keys())


def get_template(block_type, name):
    return TEMPLATES_BY_TYPE.get(block_type, {}).get(name)
