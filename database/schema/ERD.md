# مخطط قاعدة البيانات (ERD)

> مولد آليا. يعرض في GitHub وأي محرر يدعم Mermaid.
> أعمدة التتبع (created_by/updated_by/archived_by → users) محذوفة من الرسم للوضوح.

```mermaid
erDiagram
    attachments {
        UUID scenario_id FK
        UUID document_type_id FK
        VARCHAR original_name
        VARCHAR stored_path
        VARCHAR content_type
        VARCHAR extension
        BIGINT size_bytes
        VARCHAR sha256
        VARCHAR description
        BOOLEAN is_cover
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    audit_logs {
        TIMESTAMP_WITH_TIME_ZONE occurred_at
        UUID user_id FK
        VARCHAR username
        VARCHAR action
        VARCHAR entity_type
        VARCHAR entity_id
        VARCHAR entity_label
        BOOLEAN succeeded
        VARCHAR ip_address
        TEXT changes
        VARCHAR note
        UUID id PK
    }
    departments {
        VARCHAR code
        VARCHAR name_ar
        VARCHAR name_en
        VARCHAR level_code
        UUID parent_id FK
        BOOLEAN is_active
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    login_attempts {
        VARCHAR username
        VARCHAR ip_address
        BOOLEAN succeeded
        TIMESTAMP_WITH_TIME_ZONE attempted_at
        UUID id PK
    }
    notifications {
        UUID user_id FK
        VARCHAR type_code
        VARCHAR title
        TEXT body
        VARCHAR link
        VARCHAR entity_type
        VARCHAR entity_id
        BOOLEAN is_read
        TIMESTAMP_WITH_TIME_ZONE read_at
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    permissions {
        VARCHAR code
        VARCHAR module
        VARCHAR name_ar
        TEXT description
        INTEGER sort_order
        UUID id PK
    }
    reference_counters {
        VARCHAR counter_key PK
        INTEGER last_value
    }
    reference_data {
        VARCHAR category
        VARCHAR code
        VARCHAR name_ar
        VARCHAR name_en
        TEXT description
        UUID parent_id FK
        INTEGER sort_order
        BOOLEAN is_active
        BOOLEAN is_system
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    role_permissions {
        UUID role_id PK
        UUID permission_id PK
        TIMESTAMP_WITH_TIME_ZONE granted_at
        UUID granted_by FK
    }
    roles {
        VARCHAR code
        VARCHAR name_ar
        VARCHAR name_en
        TEXT description
        BOOLEAN is_system
        INTEGER sort_order
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_admin_details {
        UUID scenario_id PK
        UUID requesting_entity_id FK
        UUID beneficiary_entity_id FK
        UUID sector_id FK
        UUID department_id FK
        UUID section_id FK
        VARCHAR owner_name
        VARCHAR responsible_name
        VARCHAR project_manager
        TEXT team_members
        VARCHAR developer_entity
        VARCHAR responsible_programmer
        VARCHAR subject_expert
        VARCHAR development_type
        VARCHAR developer_company
        VARCHAR contract_no
        NUMERIC estimated_cost
        NUMERIC actual_cost
        VARCHAR funding_source
        VARCHAR ip_status
        TEXT admin_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_courses {
        UUID scenario_id FK
        UUID course_id FK
        VARCHAR course_text
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_design_details {
        UUID scenario_id PK
        BOOLEAN has_id_document
        BOOLEAN has_tna_document
        BOOLEAN has_measurable_objectives
        BOOLEAN has_storyboard
        INTEGER scenes_count
        TEXT scenes_description
        VARCHAR interaction_types
        VARCHAR interactivity_level
        BOOLEAN has_decision_points
        BOOLEAN has_multiple_paths
        BOOLEAN has_feedback
        BOOLEAN has_scoring
        BOOLEAN has_difficulty_levels
        BOOLEAN allows_retry
        BOOLEAN has_success_criteria
        BOOLEAN users_participated
        BOOLEAN ux_tests_done
        BOOLEAN has_improvement_loop
        TEXT design_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_devices {
        UUID scenario_id FK
        UUID device_id FK
        VARCHAR device_text
        INTEGER quantity
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_impact_records {
        UUID scenario_id FK
        VARCHAR record_kind
        VARCHAR impact_area
        TEXT description
        NUMERIC value_amount
        VARCHAR value_unit
        TEXT evidence
        VARCHAR data_source
        VARCHAR measurement_period
        INTEGER sample_size
        DATE measurement_date
        TEXT notes
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_objectives {
        UUID scenario_id FK
        TEXT objective_text
        BOOLEAN is_measurable
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_scenes {
        UUID scenario_id FK
        VARCHAR title
        TEXT description
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_skills {
        UUID scenario_id FK
        UUID skill_id FK
        VARCHAR skill_text
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_technical_details {
        UUID scenario_id PK
        UUID technology_id FK
        UUID engine_id FK
        VARCHAR programming_language
        VARCHAR engine_version
        VARCHAR scenario_version
        VARCHAR supported_os
        VARCHAR required_devices
        VARCHAR headset_type
        TEXT min_specs
        TEXT recommended_specs
        INTEGER devices_available
        BOOLEAN works_offline
        BOOLEAN needs_network
        BOOLEAN multi_user
        BOOLEAN supports_arabic
        BOOLEAN supports_english
        BOOLEAN has_source_files
        VARCHAR source_location
        BOOLEAN has_code_repository
        BOOLEAN has_technical_docs
        BOOLEAN has_operation_manual
        BOOLEAN has_maintenance_manual
        DATE last_update_date
        DATE last_test_date
        VARCHAR license_status
        BOOLEAN third_party_dependency
        BOOLEAN internally_modifiable
        VARCHAR support_status
        VARCHAR backup_status
        TEXT technical_issues
        TEXT technical_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_training_details {
        UUID scenario_id PK
        TEXT training_need
        TEXT problem_addressed
        TEXT current_performance
        TEXT required_performance
        UUID target_group_id FK
        VARCHAR target_job_level
        VARCHAR training_program
        VARCHAR course_type
        TEXT knowledge_targeted
        TEXT behaviors_targeted
        NUMERIC duration_hours
        INTEGER trainees_per_session
        TEXT prerequisites
        VARCHAR delivery_method
        TEXT trainer_role
        TEXT trainee_role
        BOOLEAN has_trainer_guide
        BOOLEAN has_trainee_guide
        BOOLEAN has_approved_reference
        BOOLEAN has_sop
        TEXT training_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_training_results {
        UUID scenario_id PK
        BOOLEAN has_assessment
        VARCHAR assessment_tool_type
        BOOLEAN has_pre_test
        BOOLEAN has_post_test
        INTEGER assessed_count
        NUMERIC pre_test_avg
        NUMERIC post_test_avg
        NUMERIC pass_rate
        NUMERIC objectives_rate
        NUMERIC trainee_satisfaction
        NUMERIC trainer_satisfaction
        NUMERIC beneficiary_satisfaction
        BOOLEAN has_transfer_measure
        TEXT field_results
        TEXT evidence
        VARCHAR data_source
        VARCHAR measurement_period
        INTEGER sample_size
        DATE measurement_date
        TEXT results_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_usage_profiles {
        UUID scenario_id PK
        VARCHAR run_locations
        BOOLEAN has_run_schedule
        VARCHAR usage_rate_note
        TEXT low_usage_reasons
        TEXT stop_reasons
        TEXT operational_notes
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_usage_records {
        UUID scenario_id FK
        VARCHAR record_type
        DATE period_start
        DATE period_end
        INTEGER runs_count
        INTEGER sessions_count
        INTEGER trainees_count
        INTEGER trainers_count
        NUMERIC training_hours
        INTEGER courses_count
        VARCHAR location
        TEXT notes
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenarios {
        VARCHAR reference_no
        VARCHAR name_ar
        VARCHAR name_en
        TEXT description
        UUID main_category_id FK
        UUID sub_category_id FK
        UUID training_type_id FK
        UUID simulation_type_id FK
        UUID operational_status_id FK
        DATE created_on
        DATE dev_start_date
        DATE dev_end_date
        DATE first_run_date
        VARCHAR keywords
        TEXT general_notes
        VARCHAR data_status
        VARCHAR search_text
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    system_settings {
        VARCHAR key PK
        TEXT value
        VARCHAR value_type
        VARCHAR group_code
        VARCHAR label_ar
        BOOLEAN is_public
        TIMESTAMP_WITH_TIME_ZONE updated_at
        INTEGER version
    }
    user_roles {
        UUID user_id PK
        UUID role_id PK
        TIMESTAMP_WITH_TIME_ZONE assigned_at
        UUID assigned_by FK
    }
    user_sessions {
        UUID user_id FK
        VARCHAR token_hash
        VARCHAR csrf_token
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE last_seen_at
        TIMESTAMP_WITH_TIME_ZONE expires_at
        TIMESTAMP_WITH_TIME_ZONE revoked_at
        VARCHAR revoke_reason
        VARCHAR ip_address
        VARCHAR user_agent
        UUID id PK
    }
    users {
        VARCHAR username
        VARCHAR full_name
        VARCHAR email
        VARCHAR job_title
        VARCHAR phone
        UUID department_id FK
        VARCHAR password_hash
        TIMESTAMP_WITH_TIME_ZONE password_changed_at
        BOOLEAN must_change_password
        BOOLEAN is_active
        BOOLEAN is_demo
        TIMESTAMP_WITH_TIME_ZONE last_login_at
        INTEGER failed_login_count
        TIMESTAMP_WITH_TIME_ZONE locked_until
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenarios ||--o{ attachments : "scenario_id"
    reference_data ||--o{ attachments : "document_type_id"
    users ||--o{ audit_logs : "user_id"
    departments ||--o{ departments : "parent_id"
    users ||--o{ notifications : "user_id"
    reference_data ||--o{ reference_data : "parent_id"
    roles ||--o{ role_permissions : "role_id"
    permissions ||--o{ role_permissions : "permission_id"
    users ||--o{ role_permissions : "granted_by"
    scenarios ||--o{ scenario_admin_details : "scenario_id"
    reference_data ||--o{ scenario_admin_details : "requesting_entity_id"
    reference_data ||--o{ scenario_admin_details : "beneficiary_entity_id"
    departments ||--o{ scenario_admin_details : "sector_id"
    departments ||--o{ scenario_admin_details : "department_id"
    departments ||--o{ scenario_admin_details : "section_id"
    scenarios ||--o{ scenario_courses : "scenario_id"
    reference_data ||--o{ scenario_courses : "course_id"
    scenarios ||--o{ scenario_design_details : "scenario_id"
    scenarios ||--o{ scenario_devices : "scenario_id"
    reference_data ||--o{ scenario_devices : "device_id"
    scenarios ||--o{ scenario_impact_records : "scenario_id"
    scenarios ||--o{ scenario_objectives : "scenario_id"
    scenarios ||--o{ scenario_scenes : "scenario_id"
    scenarios ||--o{ scenario_skills : "scenario_id"
    reference_data ||--o{ scenario_skills : "skill_id"
    scenarios ||--o{ scenario_technical_details : "scenario_id"
    reference_data ||--o{ scenario_technical_details : "technology_id"
    reference_data ||--o{ scenario_technical_details : "engine_id"
    scenarios ||--o{ scenario_training_details : "scenario_id"
    reference_data ||--o{ scenario_training_details : "target_group_id"
    scenarios ||--o{ scenario_training_results : "scenario_id"
    scenarios ||--o{ scenario_usage_profiles : "scenario_id"
    scenarios ||--o{ scenario_usage_records : "scenario_id"
    reference_data ||--o{ scenarios : "main_category_id"
    reference_data ||--o{ scenarios : "sub_category_id"
    reference_data ||--o{ scenarios : "training_type_id"
    reference_data ||--o{ scenarios : "simulation_type_id"
    reference_data ||--o{ scenarios : "operational_status_id"
    users ||--o{ user_roles : "user_id"
    roles ||--o{ user_roles : "role_id"
    users ||--o{ user_roles : "assigned_by"
    users ||--o{ user_sessions : "user_id"
    departments ||--o{ users : "department_id"
```
