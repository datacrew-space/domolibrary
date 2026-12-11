"""Account module providing Domo account management functionality.

This module contains classes for managing Domo accounts, credentials, configurations,
and OAuth settings.

Classes:
    DomoAccount: Main account class
    DomoAccount_Default: Base account functionality
    DomoAccountCredential: Account credential management
    DomoAccount_OAuth: OAuth account configurations
    AccountConfig: Account configuration classes
    DomoAccounts: Collection class for managing multiple accounts

Example:
    Basic account usage:

        >>> from domolibrary.classes.DomoAccount.core import DomoAccount
        >>> account = DomoAccount.from_dict(account_data)

    Working with account collections:

        >>> from domolibrary.classes.DomoAccount.core import DomoAccounts
        >>> accounts = await DomoAccounts(auth=auth).get()
"""
