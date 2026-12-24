"""Load every entity class that a lineage traversal can reach.

A traversal that starts at one entity reaches others (a dataset reaches its
publication, a publication its cards and pages), and links look those classes up
in ``DomoEntity``'s dispatch registry. Entity modules cannot import each other
without a cycle, so the package root imports this module once. Nothing below the
root may import it.
"""

from .DomoAppStudio import core as appstudio_core
from .DomoCard import core as card_core
from .DomoDataflow import core as dataflow_core
from .DomoDataset import core as dataset_core
from .DomoEverywhere import core as everywhere_core
from .DomoPage import core as page_core

# Importing a module registers its classes; the tuple names what that covers.
LINEAGE_ENTITY_MODULES = (
    appstudio_core,
    card_core,
    dataflow_core,
    dataset_core,
    everywhere_core,
    page_core,
)
