"""The areas, each in its own folder: features/<area>/ holds that area's services, and its
routes under routes/. What every area stands on (the models, the stores, the clients, the web
plumbing) stays outside, in the package's base. tests/core/test_boundaries.py reads an area
from its folder and holds the import rules between them.
"""
