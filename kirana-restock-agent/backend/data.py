"""FICTIONAL shop inventory and vendor data. Not real businesses or prices."""

SHOP = "Sample Kirana Store"
OWNER = "Shop owner"

ITEMS = {
    "TATA-SALT-1KG": {"name": "Tata Salt 1 kg", "unit": "pack", "current_stock": 4, "reorder_level": 10, "target_stock": 30},
    "ATTA-5KG": {"name": "Atta 5 kg", "unit": "bag", "current_stock": 2, "reorder_level": 8, "target_stock": 20},
    "TOOR-DAL-1KG": {"name": "Toor dal 1 kg", "unit": "packet", "current_stock": 25, "reorder_level": 10, "target_stock": 30},
}

VENDORS = {
    "V-01": {"name": "Sharma Wholesale", "contact": "Sharma ji", "delivery_days": 1, "min_order_value": 500,
             "prices": {"TATA-SALT-1KG": 24, "ATTA-5KG": 260, "TOOR-DAL-1KG": 140}, "out_of_stock": []},
    "V-02": {"name": "Gupta Traders", "contact": "Gupta ji", "delivery_days": 2, "min_order_value": 300,
             "prices": {"TATA-SALT-1KG": 22, "ATTA-5KG": 255, "TOOR-DAL-1KG": 150}, "out_of_stock": []},
    "V-03": {"name": "City Cash and Carry", "contact": "City C&C team", "delivery_days": 3, "min_order_value": 1000,
             "prices": {"TATA-SALT-1KG": 21, "ATTA-5KG": 240, "TOOR-DAL-1KG": 135}, "out_of_stock": ["ATTA-5KG"]},
}
