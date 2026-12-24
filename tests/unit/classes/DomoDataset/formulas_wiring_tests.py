"""Unit tests for DomoDataset.Formulas wiring.

Verifies that instantiating a DomoDataset sets up the Formulas
sub-entity manager without making any API calls.
"""

from __future__ import annotations

import pytest

import domolibrary.auth as dmda
from domolibrary.auth import token as dmda_token
from domolibrary.classes.DomoDataset.dataset_default import DomoDataset_Default
from domolibrary.classes.DomoDataset.manager_formulas import DomoDataset_FormulasManager


@pytest.fixture
def mock_auth():
    return dmda_token.DomoTokenAuth(
        domo_instance="test-instance",
        domo_access_token="test-token",
    )


@pytest.mark.unit
def test_dataset_formulas_is_not_none(mock_auth):
    """DomoDataset_Default should wire Formulas in __post_init__."""
    dataset = DomoDataset_Default(
        id="ds-001",
        auth=mock_auth,
        raw={},
    )
    assert dataset.Formulas is not None


@pytest.mark.unit
def test_dataset_formulas_is_correct_type(mock_auth):
    """DomoDataset_Default.Formulas should be DomoDataset_FormulasManager."""
    dataset = DomoDataset_Default(
        id="ds-001",
        auth=mock_auth,
        raw={},
    )
    assert isinstance(dataset.Formulas, DomoDataset_FormulasManager)


@pytest.mark.unit
def test_dataset_formulas_parent_is_dataset(mock_auth):
    """DomoDataset_Default.Formulas.parent should point back to the dataset."""
    dataset = DomoDataset_Default(
        id="ds-002",
        auth=mock_auth,
        raw={},
    )
    assert dataset.Formulas.parent is dataset


@pytest.mark.unit
def test_dataset_formulas_auth_delegates_to_parent(mock_auth):
    """DomoDataset_FormulasManager.auth should return the dataset's auth."""
    dataset = DomoDataset_Default(
        id="ds-003",
        auth=mock_auth,
        raw={},
    )
    assert dataset.Formulas.auth is mock_auth


@pytest.mark.unit
def test_dataset_formulas_beast_modes_starts_empty(mock_auth):
    """DomoDataset_Default.Formulas.beast_modes should start as empty list."""
    dataset = DomoDataset_Default(
        id="ds-004",
        auth=mock_auth,
        raw={},
    )
    assert dataset.Formulas.beast_modes == []
