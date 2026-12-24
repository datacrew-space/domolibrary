"""
Cloud Amplifier Route Functions

This module provides functions for managing Domo Cloud Amplifier integrations,
including integration management, warehouse configuration, and database operations.

The module is organized into functional areas:
- core: Core integration management (get, create, update, delete)
- metadata: Metadata and schema operations (databases, schemas, tables, federated metadata)
- utils: Utility functions for request body generation
- exceptions: All Cloud Amplifier-related exception classes

Functions:
    get_integrations: Retrieve all Cloud Amplifier integrations
    get_integration_by_id: Retrieve a specific integration by ID
    get_integration_permissions: Get permissions for integrations
    check_for_colliding_datasources: Check for dataset collisions
    get_federated_source_metadata: Retrieve federated source metadata
    get_integration_warehouses: list available compute warehouses
    get_databases: list databases for an integration
    get_schemas: list schemas for a database
    get_tables: list tables for a schema
    convert_federated_to_cloud_amplifier: Convert federated dataset to Cloud Amplifier
    create_integration: Create a new Cloud Amplifier integration
    update_integration_warehouses: Update compute warehouses
    update_integration: Update an existing integration
    delete_integration: Delete a Cloud Amplifier integration

Utility Functions:
    create_integration_body: Generate request body for integration creation

Exception Classes:
    CloudAmplifier_GET_Error: Raised when integration retrieval fails
    SearchCloudAmplifierNotFoundError: Raised when integration search returns no results
    CloudAmplifier_CRUD_Error: Raised when integration create/update/delete operations fail
"""
