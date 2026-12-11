# Dead-code candidates (public names with no reference)

This is a report, not a change list. This is a library, so a public name with
no caller here may still be used by downstream code. Nothing below is deleted.
Decide per name.

## How the list was built

1. `uvx vulture@2.14 src --min-confidence 60` reported 1158 unused names.
2. Underscore names were dropped: they are handled by the cleanup (unused
   private helpers are deleted in the same branch).
3. For each remaining name, every tracked text file (`src`, `tests`, `docs`,
   `examples`, `scripts`, `apidocs`, `tests/unit/import_surface.json`, markdown,
   notebooks, YAML) was searched for the whole word. A name stays on the list
   only when it appears on no line other than its own definition. A bare
   `"name",` line inside an `__all__` was not counted as a reference.
4. 285 names in 73 modules remain. The filter is deliberately conservative: a
   name that shares its spelling with any other identifier or word anywhere in
   the repo (for example `get_owner`, `update`, `delete`) was filtered out, so
   this list under-reports. Vulture also cannot see calls made through
   `getattr`, entity-type dispatch registries, dataclass field use, or
   subclass overrides of base-class hooks. Treat "variable" entries (dataclass
   fields, enum members, Pydantic fields) as the least likely to be dead.
5. Line numbers refer to the tree at the commit that adds this file.

## Modules with no importer (not deleted)

These modules are not named by any other file. All three define public entity
classes, so they were kept:

- `src/domolibrary/classes/DomoAi.py`
- `src/domolibrary/classes/DomoFileShare.py`
- `src/domolibrary/classes/DomoScheduledReport.py`

`src/domolibrary/classes/DomoDataset/stream_configs/_register.py` is imported
by nothing in `src`; only `docs/design_patterns/dynamic-property-registration.md`
names it, so it was kept under the "a doc names it" rule.

## Candidates by module

### `src/domolibrary/classes/DomoAccount/account_configs/snowflake.py`

- `partition_strategy` (variable, line 66, 60%)
- `bandwidth_limit` (variable, line 67, 60%)
- `encryption_type` (variable, line 364, 60%)

### `src/domolibrary/classes/DomoAccount/account_credential.py`

- `update_target_user_password` (method, line 428, 60%)
- `regenerate_target_access_token` (method, line 568, 60%)

### `src/domolibrary/classes/DomoAccount/account_oauth.py`

- `jira_on_prem_oauth_config` (variable, line 85, 60%)

### `src/domolibrary/classes/DomoAccount/core.py`

- `get_oauths` (method, line 222, 60%)

### `src/domolibrary/classes/DomoAppDb.py`

- `upsert_document` (method, line 839, 60%)

### `src/domolibrary/classes/DomoApplication/Application.py`

- `find_next_job_schedule` (method, line 142, 60%)

### `src/domolibrary/classes/DomoApplication/Job_Watchdog.py`

- `MAX_INDEXING_TIME` (variable, line 152, 60%)
- `ROW_COUNT_VARIANCE` (variable, line 153, 60%)
- `EXECUTION_VARIANCE` (variable, line 154, 60%)
- `ERROR_DETECTION` (variable, line 155, 60%)
- `LAST_DATA_UPDATED` (variable, line 156, 60%)
- `CUSTOM_QUERY` (variable, line 157, 60%)

### `src/domolibrary/classes/DomoCard/lineage.py`

- `validate_datasources` (method, line 221, 60%)

### `src/domolibrary/classes/DomoCardGaps.py`

- `get_cards_via_core` (method, line 23, 60%)
- `get_kpi_definition_via_core` (method, line 48, 60%)

### `src/domolibrary/classes/DomoCodeEngine/CodeEngine.py`

- `get_owner` (method, line 1412, 60%)
- `describe_all` (method, line 1719, 60%)

### `src/domolibrary/classes/DomoCodeEngine/Manifest_Argument.py`

- `extract_inner_list` (method, line 240, 60%)

### `src/domolibrary/classes/DomoCodeEngine/Manifest_Function.py`

- `validate_json_to_manifest` (method, line 205, 60%)

### `src/domolibrary/classes/DomoDatacenter.py`

- `search_cards` (method, line 164, 60%)
- `search_codeengine` (method, line 260, 60%)

### `src/domolibrary/classes/DomoDataflow/action/base.py`

- `get_registered_action_types` (function, line 167, 60%)
- `get_unregistered_action_types` (function, line 172, 60%)
- `convert_to_sql` (method, line 423, 60%)

### `src/domolibrary/classes/DomoDataflow/action/manager.py`

- `convert_tile_to_sql` (method, line 514, 60%)
- `convert_entire_workflow_to_sql` (method, line 548, 60%)

### `src/domolibrary/classes/DomoDataflow/action/sql_converter.py`

- `tile_operation` (function, line 46, 60%)
- `quote_literal` (function, line 100, 60%)

### `src/domolibrary/classes/DomoDataflow/core.py`

- `JupyterWorkspace` (variable, line 66, 60%)
- `get_jupyter_config` (method, line 184, 60%)
- `get_versions` (method, line 341, 60%)

### `src/domolibrary/classes/DomoDataflow/history.py`

- `get_execution_history` (method, line 155, 60%)

### `src/domolibrary/classes/DomoDataflowGaps.py`

- `put_dataflow_tags_by_id_via_core` (method, line 23, 60%)

### `src/domolibrary/classes/DomoDataset/dataset_default.py`

- `DomoDataset_NoTransportType_Error` (class, line 43, 60%)

### `src/domolibrary/classes/DomoDataset/manager.py`

- `search_by_tags` (method, line 184, 60%)

### `src/domolibrary/classes/DomoDataset/pdp.py`

- `NOT_EQUALS` (variable, line 26, 60%)
- `BETWEEN` (variable, line 31, 60%)
- `NOT_BETWEEN` (variable, line 32, 60%)
- `NOT_CONTAINS` (variable, line 36, 60%)
- `STARTS_WITH` (variable, line 37, 60%)
- `ENDS_WITH` (variable, line 38, 60%)
- `IS_NULL` (variable, line 39, 60%)
- `IS_NOT_NULL` (variable, line 40, 60%)
- `COMPUTED` (variable, line 50, 60%)
- `ARCHIVED` (variable, line 61, 60%)
- `find_relationship` (method, line 122, 60%)
- `remove_parameter` (method, line 214, 60%)
- `remove_policy` (method, line 325, 60%)
- `get_policy_by_id` (method, line 333, 60%)
- `get_policy_by_name` (method, line 344, 60%)
- `get_active_policies` (method, line 352, 60%)

### `src/domolibrary/classes/DomoDataset/schema.py`

- `replace_tag` (method, line 60, 60%)
- `change_col_order` (method, line 131, 60%)
- `update_schema_descriptions` (method, line 241, 60%)

### `src/domolibrary/classes/DomoDataset/stream_configs/snowflake.py`

- `partition_column_dropdown_format` (variable, line 180, 60%)
- `include_partition` (variable, line 181, 60%)
- `upsert_key_columns` (variable, line 297, 60%)
- `source_name` (variable, line 360, 60%)

### `src/domolibrary/classes/DomoEverywhere/core.py`

- `get_card_calc_dspub_map` (method, line 931, 60%)
- `get_doc_preview_metadata` (method, line 963, 60%)
- `get_doc_preview_file` (method, line 1001, 60%)
- `get_chart_color_palettes` (method, line 1074, 60%)
- `get_orchestration_entity` (method, line 1106, 60%)
- `get_custom_map` (method, line 1141, 60%)
- `get_shared_beastmode_map` (method, line 1240, 60%)
- `get_beastmode_templates` (method, line 1272, 60%)

### `src/domolibrary/classes/DomoFileShare.py`

- `add_permissions` (method, line 137, 60%)

### `src/domolibrary/classes/DomoFileset/__init__.py`

- `get_by_path` (method, line 508, 60%)
- `delete_by_id` (method, line 702, 60%)
- `delete_by_path` (method, line 747, 60%)
- `rag_chat` (method, line 950, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/allowlist.py`

- `add_ips` (method, line 156, 60%)
- `remove_ips` (method, line 191, 60%)
- `toggle_is_filter_all_traffic_enabled` (method, line 259, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/api_client.py`

- `upsert_client` (method, line 386, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/bootstrap.py`

- `feature_ls` (variable, line 45, 60%)
- `get_features` (method, line 152, 60%)
- `is_feature_accountsv2_enabled` (method, line 183, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/brandkit.py`

- `set_active_palette` (method, line 442, 60%)
- `get_palette_by_id` (method, line 505, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/core.py`

- `upsert_authorized_domains` (method, line 214, 60%)
- `upsert_authorized_custom_app_domains` (method, line 300, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/instance_switcher.py`

- `add_mapping` (method, line 288, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/role.py`

- `add_user` (method, line 269, 60%)
- `set_as_default_role` (method, line 303, 60%)

### `src/domolibrary/classes/DomoInstanceConfig/scheduler_policies.py`

- `FIFTEEN_MINUTES` (variable, line 33, 60%)
- `THIRTY_MINUTES` (variable, line 34, 60%)

### `src/domolibrary/classes/DomoJupyter/Account.py`

- `share_with_workspace` (method, line 168, 60%)
- `regenerate_failed_password` (method, line 227, 60%)
- `regenerate_failed_token` (method, line 288, 60%)

### `src/domolibrary/classes/DomoJupyter/DataSource.py`

- `get_dataset` (method, line 37, 60%)
- `share_with_workspace_as_input_datasource` (method, line 82, 60%)
- `share_with_workspace_as_output_datasource` (method, line 93, 60%)

### `src/domolibrary/classes/DomoJupyter/Jupyter.py`

- `remove_config_account` (method, line 653, 60%)
- `remove_config_input_datasource` (method, line 671, 60%)
- `remove_config_output_datasource` (method, line 688, 60%)
- `prune_vestigial_accounts` (method, line 705, 60%)
- `get_notebooks` (method, line 814, 60%)
- `sync_content` (method, line 1014, 60%)
- `add_input_dataset` (method, line 1211, 60%)
- `add_output_dataset` (method, line 1265, 60%)
- `search_workspace_by_name` (method, line 1373, 60%)

### `src/domolibrary/classes/DomoObjective/key_result.py`

- `update_tags` (method, line 150, 60%)
- `get_chart` (method, line 205, 60%)
- `get_values` (method, line 228, 60%)

### `src/domolibrary/classes/DomoPage/core.py`

- `get_children` (method, line 436, 60%)

### `src/domolibrary/classes/DomoSandbox/core.py`

- `convert_lineage_to_dataframe` (method, line 132, 60%)
- `set_permissions` (method, line 240, 60%)
- `set_instance_access` (method, line 282, 60%)
- `promote_and_link` (method, line 306, 60%)
- `list_instances` (method, line 400, 60%)

### `src/domolibrary/classes/DomoUser.py`

- `CreateUser_MissingRoleError` (class, line 55, 60%)
- `default_img_bytes` (variable, line 81, 60%)
- `upsert_avatar` (method, line 579, 60%)
- `toggle_direct_signon_access` (method, line 620, 60%)
- `get_virtual_user_by_subscriber_instance` (method, line 946, 60%)

### `src/domolibrary/classes/activity_log.py`

- `ACCESS_TOKEN` (variable, line 19, 60%)
- `APPDB_COLLECTION` (variable, line 24, 60%)
- `APPDB_DATASTORE` (variable, line 25, 60%)
- `AUTHORITY` (variable, line 26, 60%)
- `BEAST_MODE_FORMULA` (variable, line 27, 60%)
- `BUZZ_GROUP_CHAT` (variable, line 29, 60%)
- `BUZZ_THREAD` (variable, line 30, 60%)
- `CHART_COLOR_PALETTE` (variable, line 32, 60%)
- `CUSTOMER_STATE` (variable, line 35, 60%)
- `CUSTOMER_TIER` (variable, line 36, 60%)
- `DATA_SCIENCE_NOTEBOOK` (variable, line 37, 60%)
- `DEPLOYMENT` (variable, line 41, 60%)
- `DRILL_VIEW` (variable, line 42, 60%)
- `EASY_INVITE_LINK` (variable, line 43, 60%)
- `ENABLED` (variable, line 44, 60%)
- `FILE` (variable, line 45, 60%)
- `FILE_VERSION` (variable, line 46, 60%)
- `LICENSE_PAGE` (variable, line 48, 60%)
- `LOGIN_SETTINGS` (variable, line 49, 60%)
- `PDP_FILTER` (variable, line 51, 60%)
- `PDP_POLICY` (variable, line 52, 60%)
- `PAGE_ANALYZER` (variable, line 54, 60%)
- `PAGE_COLLECTION` (variable, line 55, 60%)
- `PROJECT` (variable, line 56, 60%)
- `PROJECT_LIST` (variable, line 57, 60%)
- `PROJECT_TASK` (variable, line 58, 60%)
- `PROJECT_TASK_ATTACHMENT` (variable, line 59, 60%)
- `PROJECT_TASK_OWNER` (variable, line 60, 60%)
- `PROXIER_EMAIL` (variable, line 61, 60%)
- `PUBLIC_EMBED_URL` (variable, line 62, 60%)
- `REPOSITORY_AUTHORIZATION` (variable, line 65, 60%)
- `SEGMENT` (variable, line 67, 60%)
- `SSO_PAGE` (variable, line 68, 60%)
- `SUBSCRIBER` (variable, line 69, 60%)
- `USER_STATE` (variable, line 71, 60%)
- `VARIABLE_CONTROL` (variable, line 73, 60%)
- `NOTEBOOK_VIEW` (variable, line 74, 60%)
- `VIRTUAL_USER` (variable, line 76, 60%)
- `WORKBENCH_AGENT` (variable, line 77, 60%)
- `WORKBENCH_JOB` (variable, line 78, 60%)
- `WORKBENCH_SCHEDULE` (variable, line 79, 60%)

### `src/domolibrary/classes/subentity/Relationships.py`

- `SUBSCRIBES_TO` (variable, line 77, 60%)
- `PUBLISHED_VIA` (variable, line 78, 60%)
- `HAS_ACCOUNT_ACCESS` (variable, line 88, 60%)
- `get_relationships_by_type` (method, line 150, 60%)
- `get_membership_relationships` (method, line 162, 60%)
- `get_lineage_relationships` (method, line 166, 60%)
- `get_relationship_summary` (method, line 264, 60%)
- `get_all_relationship_summaries` (method, line 277, 60%)

### `src/domolibrary/classes/subentity/lineage/base.py`

- `check_is_federated` (method, line 1775, 60%)

### `src/domolibrary/classes/subentity/lineage/publish_lineage.py`

- `DomoLineage_PublishMixin` (class, line 29, 60%)

### `src/domolibrary/classes/subentity/schedule.py`

- `is_due_now` (method, line 558, 60%)

### `src/domolibrary/classes/subentity/trigger.py`

- `WEBHOOK` (variable, line 53, 60%)
- `get_schedule_events` (method, line 447, 60%)
- `has_any_schedules` (method, line 554, 60%)
- `has_any_dataset_triggers` (method, line 558, 60%)

### `src/domolibrary/client/response.py`

- `get_cache_headers` (method, line 79, 60%)

### `src/domolibrary/integrations/graphs/mermaid/mermaid_diagram.py`

- `add_entity_dependency` (method, line 152, 60%)
- `add_federation_node` (method, line 180, 60%)

### `src/domolibrary/integrations/graphs/mermaid/mermaid_erd.py`

- `CARDINALITY_ONE_TO_MANY` (variable, line 126, 60%)

### `src/domolibrary/models/account.py`

- `account_template_authorization_id` (variable, line 15, 60%)
- `account_template_id` (variable, line 18, 60%)
- `credentials_type` (variable, line 23, 60%)
- `secret_id` (variable, line 30, 60%)
- `secret_manager_account_id` (variable, line 31, 60%)
- `validation_reason` (variable, line 37, 60%)
- `validation_status` (variable, line 38, 60%)
- `validation_status_changed_at` (variable, line 39, 60%)

### `src/domolibrary/models/ai.py`

- `general_settings` (variable, line 15, 60%)

### `src/domolibrary/models/application.py`

- `image_location` (variable, line 20, 60%)
- `internal_authorities` (variable, line 21, 60%)
- `k8s` (variable, line 24, 60%)
- `strict_validation` (variable, line 27, 60%)
- `verify_ownership` (variable, line 29, 60%)

### `src/domolibrary/models/card.py`

- `badge_updated` (variable, line 16, 60%)
- `creator_id` (variable, line 19, 60%)
- `drill_path` (variable, line 22, 60%)
- `is_current_user_owner` (variable, line 24, 60%)

### `src/domolibrary/models/codeengine.py`

- `package_source` (variable, line 22, 60%)

### `src/domolibrary/models/dataflow.py`

- `abandoned` (variable, line 14, 60%)
- `dap_data_flow_id` (variable, line 17, 60%)
- `engine_properties` (variable, line 23, 60%)
- `execution_count` (variable, line 24, 60%)
- `execution_success_count` (variable, line 25, 60%)
- `hydration_state` (variable, line 28, 60%)
- `never_abandon` (variable, line 35, 60%)
- `num_inputs` (variable, line 36, 60%)
- `num_outputs` (variable, line 37, 60%)
- `password_protected` (variable, line 39, 60%)
- `paused` (variable, line 40, 60%)
- `responsible_user_id` (variable, line 41, 60%)
- `run_state` (variable, line 43, 60%)
- `subset_processing` (variable, line 44, 60%)
- `triggered_by_input` (variable, line 45, 60%)
- `use_legacy_trigger_behavior` (variable, line 46, 60%)

### `src/domolibrary/models/dataset.py`

- `total_group_count` (variable, line 61, 60%)

### `src/domolibrary/models/grant.py`

- `admin_level` (variable, line 14, 60%)
- `assignable_by_customer` (variable, line 15, 60%)
- `authority_ui_group` (variable, line 17, 60%)
- `depends_on_authorities` (variable, line 18, 60%)
- `depends_on_feature` (variable, line 21, 60%)
- `implicit_authorities` (variable, line 23, 60%)
- `role_ids` (variable, line 26, 60%)
- `system_group` (variable, line 27, 60%)

### `src/domolibrary/models/jupyter.py`

- `current_user_instance_types` (variable, line 14, 60%)
- `feature_flags` (variable, line 17, 60%)
- `jupyter_kernels` (variable, line 20, 60%)
- `user_access` (variable, line 25, 60%)

### `src/domolibrary/models/page.py`

- `is_favorite` (variable, line 17, 60%)
- `page_analyzer_settings` (variable, line 20, 60%)

### `src/domolibrary/models/pdp.py`

- `data_source_permissions` (variable, line 15, 60%)

### `src/domolibrary/models/publication.py`

- `data_app_views` (variable, line 15, 60%)
- `data_apps` (variable, line 16, 60%)
- `data_sets` (variable, line 17, 60%)
- `embed_data_apps` (variable, line 19, 60%)
- `embed_pages` (variable, line 20, 60%)
- `execution_end_time` (variable, line 21, 60%)
- `execution_estimated_completion_time` (variable, line 22, 60%)
- `execution_start_time` (variable, line 25, 60%)
- `execution_status_description` (variable, line 26, 60%)
- `execution_type` (variable, line 29, 60%)
- `has_duplicate` (variable, line 30, 60%)
- `invalid_card_subscribers` (variable, line 32, 60%)
- `invalid_data_app_subscribers` (variable, line 35, 60%)
- `invalid_data_app_view_subscribers` (variable, line 38, 60%)
- `invalid_dataset_subscribers` (variable, line 41, 60%)
- `invalid_page_subscribers` (variable, line 44, 60%)
- `invalid_subscribers` (variable, line 47, 60%)
- `total_subscribers` (variable, line 53, 60%)

### `src/domolibrary/models/role.py`

- `authority_count` (variable, line 14, 60%)

### `src/domolibrary/models/stream.py`

- `account_template` (variable, line 15, 60%)
- `connector_outputs` (variable, line 21, 60%)
- `current_execution` (variable, line 24, 60%)
- `current_execution_state` (variable, line 25, 60%)
- `inactive_schedule_code` (variable, line 31, 60%)
- `invalid_execution_id` (variable, line 34, 60%)
- `last_successful_execution` (variable, line 36, 60%)
- `schedule_assertion` (variable, line 41, 60%)
- `schedule_retry_count` (variable, line 43, 60%)
- `schedule_retry_expression` (variable, line 44, 60%)
- `schedule_state` (variable, line 48, 60%)
- `schema_definition` (variable, line 49, 60%)

### `src/domolibrary/models/user.py`

- `invitor_user_id` (variable, line 21, 60%)
- `system_user` (variable, line 27, 60%)
- `user_name` (variable, line 29, 60%)
- `user_type` (variable, line 30, 60%)

### `src/domolibrary/models/workflow.py`

- `last_version_updated_on` (variable, line 20, 60%)
- `user_permissions` (variable, line 27, 60%)

### `src/domolibrary/routes/ai.py`

- `NUMBERED` (variable, line 170, 60%)
- `PARAGRAPH` (variable, line 171, 60%)

### `src/domolibrary/routes/card.py`

- `DOMOAPP` (variable, line 92, 60%)
- `DRILLPATH` (variable, line 93, 60%)
- `MASONDATA` (variable, line 94, 60%)
- `OWNERS` (variable, line 96, 60%)
- `PROBLEMS` (variable, line 98, 60%)

### `src/domolibrary/routes/card_gaps.py`

- `create_kpi_card` (function, line 39, 60%)

### `src/domolibrary/routes/codeengine/core.py`

- `VERSIONS` (variable, line 63, 60%)
- `FUNCTIONS` (variable, line 64, 60%)
- `CODE` (variable, line 65, 60%)

### `src/domolibrary/routes/datacenter/core.py`

- `REDSHIFT` (variable, line 88, 60%)
- `MAGICV2` (variable, line 96, 60%)
- `REQUESTED` (variable, line 122, 60%)
- `descendantCounts` (variable, line 153, 60%)
- `ancestorCounts` (variable, line 154, 60%)

### `src/domolibrary/utils/logging/colored_logger.py`

- `critical_sync` (method, line 803, 60%)
- `log_sync` (method, line 809, 60%)
