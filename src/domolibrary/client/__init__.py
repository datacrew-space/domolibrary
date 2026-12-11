"""Client package public API.

Keep this module minimal to avoid circular imports. Individual modules should
import concrete symbols directly from submodules (for example
``from domolibrary.auth.base import DomoAuth``) rather than relying on
package-level re-exports.

The client modules are still available via dot notation:
- domolibrary.auth
- domolibrary.entities
- etc.
"""
