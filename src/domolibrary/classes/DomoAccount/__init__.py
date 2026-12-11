"""Account module providing Domo account management functionality.

This module contains classes for managing Domo accounts, credentials, configurations,
and OAuth settings.

Classes:
    DomoAccount: Main account class
    DomoAccount_Default: Base account functionality
    DomoAccount_Credential: Account credential management
    DomoAccount_OAuth: OAuth account configurations
    AccountConfig: Account configuration classes
    DomoAccounts: Collection class for managing multiple accounts

Example:
    Basic account usage:

        >>> from domolibrary.classes.Account import DomoAccount
        >>> account = DomoAccount.from_dict(account_data)

    Working with account collections:

        >>> from domolibrary.classes.Account import DomoAccounts
        >>> accounts = await DomoAccounts(auth=auth).get()
"""
