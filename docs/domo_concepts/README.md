# Domo Concepts Documentation

> **Last Updated:** 2025-11-25

This directory contains conceptual documentation about Domo features and how domolibrary models them.

## Available Guides

### ✅ Federated and Published Entities

**[federated_and_published_entities.md](federated_and_published_entities.md)**

Comprehensive guide to understanding cross-instance data sharing in Domo:

- **What you'll learn:**
  - Difference between federated (generic) and published (subscription-based) entities
  - Entity class hierarchy and factory patterns
  - Working with subscriptions and publications
  - Lineage tracking across instances
  - Complete API reference

- **Who should read this:**
  - Anyone working with Domo Everywhere
  - Developers building cross-instance integrations
  - Users tracing data lineage across federated entities

- **Key topics:**
  - `FederationContext`: federation as a composed helper, not a subclass
  - Subscription discovery and management
  - Parent entity retrieval across instances
  - Schema validation for federated datasets
  - Best practices and troubleshooting

- **Size:** ~47KB comprehensive guide with code examples and diagrams

### ✅ Understanding Domo Streams and Connectors

**[understanding_domo_streams_and_connectors.md](understanding_domo_streams_and_connectors.md)**

Complete guide to working with Domo data connectors and streams:

- **What you'll learn:**
  - What streams are and how they work
  - Accessing stream configuration
  - Working with different connector types
  - Unified property access across connectors
  - Stream management and validation

- **Who should read this:**
  - Users connecting external data to Domo
  - Developers auditing or managing connectors
  - Anyone working with database, cloud storage, or API connectors

- **Key topics:**
  - Stream lifecycle and components
  - Database connectors (Snowflake, Athena, PostgreSQL)
  - Cloud storage connectors (S3, GCS)
  - Spreadsheet and analytics connectors
  - Cross-connector SQL query extraction
  - Configuration validation patterns

- **Size:** ~23KB user guide with practical examples

---

## Planned Guides

### 📋 Future Documentation

The following conceptual guides are planned for future releases:

1. **Dataset Operations and Schema Management**
   - Dataset types and capabilities
   - Schema management patterns
   - Data upload workflows
   - Query patterns (private vs. public)

2. **Lineage and Data Flow**
   - Understanding lineage relationships
   - Upstream and downstream dependencies
   - Cross-instance lineage tracing
   - Lineage visualization

3. **Authentication and Multi-Instance Management**
   - Authentication patterns (token, full, developer)
   - Managing multiple instance credentials
   - Secure credential storage
   - Auth switching patterns

4. **Card and Page Management**
   - Card types and capabilities
   - Page composition
   - Content organization
   - Publishing and sharing

5. **Domo Everywhere Deep Dive**
   - Publication management
   - Subscription lifecycle
   - Content synchronization
   - Multi-tenant patterns

---

## Contributing

### Adding New Conceptual Documentation

When creating new documentation for this directory:

1. **Choose the right content:**
   - High-level Domo concepts
   - How domolibrary models Domo features
   - Cross-cutting patterns that span multiple entity types
   - User-facing explanations (not implementation details)

2. **Follow the template:**
   ```markdown
   # Title

   > Last Updated: YYYY-MM-DD
   > Status: ✅ Complete / 🔄 In Progress / 📋 Planned

   ## Table of Contents

   ## Overview

   ## Core Concepts

   ## Working with [Feature]

   ## Code Examples

   ## API Reference

   ## Best Practices

   ## Troubleshooting

   ## Related Documentation
   ```

3. **Include visuals:**
   - Use Mermaid diagrams for workflows and hierarchies
   - Tables for comparisons and reference data
   - Code examples with clear annotations

4. **Link extensively:**
   - Reference source code when appropriate
   - Link to related documentation

5. **Update this README:**
   - Add the new guide to "Available Guides"
   - Update the planned guides list
   - Keep descriptions concise but informative

### Quality Standards

All conceptual documentation should be:

- ✅ **Comprehensive** - Cover the topic thoroughly
- ✅ **Actionable** - Include runnable code examples
- ✅ **Accurate** - Based on actual implementation
- ✅ **Maintainable** - Clear structure for future updates
- ✅ **Visual** - Diagrams and tables for complex concepts

### Review Checklist

Before merging new conceptual documentation:

- [ ] Includes table of contents
- [ ] Has "Last Updated" date
- [ ] Contains code examples
- [ ] Includes mermaid diagrams where helpful
- [ ] Has API reference section
- [ ] Includes troubleshooting section
- [ ] Links to related documentation
- [ ] Added to this README
- [ ] Added to main docs/README.md

---

## Related Documentation

- [Main Documentation Index](../README.md)
- [Architecture & Design](../design_patterns/)
- [Design Patterns](../design_patterns/)
- [Code Standards](../../CODING_STANDARDS.md)

---

*For code standards, see [`CODING_STANDARDS.md`](../../CODING_STANDARDS.md).*
