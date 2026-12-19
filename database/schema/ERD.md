# مخطط قاعدة البيانات (ERD)

> مولد آليا. يعرض في GitHub وأي محرر يدعم Mermaid.
> أعمدة التتبع (created_by/updated_by/archived_by → users) محذوفة من الرسم للوضوح.

```mermaid
erDiagram
    approvals {
        UUID scenario_id FK
        UUID approved_by FK
        TIMESTAMP_WITH_TIME_ZONE approved_at
        TEXT comment
        INTEGER completeness_pct
        INTEGER verification_pct
        TIMESTAMP_WITH_TIME_ZONE revoked_at
        UUID revoked_by FK
        TEXT revoke_reason
        UUID id PK
    }
    assignment_sections {
        UUID assignment_id FK
        VARCHAR section_code
        UUID id PK
    }
    assignments {
        VARCHAR assignment_no
        UUID scenario_id FK
        UUID assignee_id FK
        TEXT description
        DATE assigned_on
        DATE due_date
        VARCHAR priority
        VARCHAR status
        TEXT employee_notes
        TEXT reviewer_notes
        TIMESTAMP_WITH_TIME_ZONE completed_at
        TIMESTAMP_WITH_TIME_ZONE due_soon_sent_at
        TIMESTAMP_WITH_TIME_ZONE overdue_sent_at
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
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
    dashboard_settings {
        VARCHAR key PK
        TEXT value
        TIMESTAMP_WITH_TIME_ZONE updated_at
        INTEGER version
    }
    demo_dashboard_settings {
        VARCHAR key PK
        TEXT value
        TIMESTAMP_WITH_TIME_ZONE updated_at
        INTEGER version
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
    evaluation_criteria {
        VARCHAR code
        BOOLEAN is_active
        BOOLEAN is_system
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    evaluation_criteria_sets {
        INTEGER set_no PK
        TEXT note
        TIMESTAMP_WITH_TIME_ZONE created_at
    }
    evaluation_criteria_versions {
        UUID criterion_id FK
        INTEGER set_no FK
        VARCHAR name_ar
        TEXT description
        INTEGER weight
        INTEGER sort_order
        UUID id PK
    }
    evaluation_scores {
        UUID evaluation_id FK
        UUID criterion_version_id FK
        VARCHAR state
        SMALLINT score
        TEXT justification
        TEXT evidence
        UUID evaluated_by FK
        TIMESTAMP_WITH_TIME_ZONE evaluated_at
        UUID id PK
    }
    import_batches {
        VARCHAR file_name
        VARCHAR status
        INTEGER total_rows
        INTEGER valid_rows
        INTEGER error_rows
        INTEGER duplicate_rows
        INTEGER imported_rows
        TEXT payload
        TEXT result_summary
        TIMESTAMP_WITH_TIME_ZONE committed_at
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    improvement_opportunities {
        UUID scenario_id FK
        UUID gap_id FK
        TEXT opportunity
        TEXT proposed_action
        UUID priority_id FK
        VARCHAR responsible
        DATE target_date
        NUMERIC estimated_cost
        TEXT resources
        VARCHAR status
        TEXT outcome
        TEXT evidence
        UUID attachment_id FK
        DATE completed_on
        TIMESTAMP_WITH_TIME_ZONE urgent_sent_at
        BOOLEAN is_demo
        VARCHAR request_no UK
        VARCHAR source
        UUID requesting_entity_id FK
        VARCHAR change_type
        VARCHAR change_size
        UUID recommendation_id FK
        VARCHAR decision
        BOOLEAN self_approved
        VARCHAR closed_version
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    kpi_definitions {
        VARCHAR code
        VARCHAR name_ar
        TEXT description
        VARCHAR kpi_type
        TEXT formula
        VARCHAR unit
        VARCHAR data_source
        VARCHAR frequency
        VARCHAR direction
        NUMERIC baseline
        NUMERIC target
        VARCHAR owner
        TEXT notes
        INTEGER sort_order
        BOOLEAN is_system
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    kpi_records {
        UUID kpi_id FK
        DATE period_start
        DATE period_end
        NUMERIC numerator
        NUMERIC denominator
        NUMERIC value
        NUMERIC target
        NUMERIC achievement_pct
        TEXT notes
        TIMESTAMP_WITH_TIME_ZONE recorded_at
        UUID recorded_by FK
        UUID id PK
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
    review_comments {
        UUID scenario_id FK
        VARCHAR section_code
        VARCHAR field_name
        TEXT comment
        TIMESTAMP_WITH_TIME_ZONE resolved_at
        UUID resolved_by FK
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
    scenario_files {
        UUID scenario_id FK
        UUID file_type_id FK
        VARCHAR storage_type
        VARCHAR location
        VARCHAR file_version
        VARCHAR holder
        DATE last_backup_date
        VARCHAR notes
        INTEGER sort_order
        TIMESTAMP_WITH_TIME_ZONE created_at
        UUID id PK
    }
    scenario_evaluations {
        VARCHAR evaluation_no
        UUID scenario_id FK
        INTEGER set_no FK
        VARCHAR status
        TEXT summary
        NUMERIC result_score
        INTEGER result_pct
        INTEGER coverage_pct
        UUID approved_by FK
        TIMESTAMP_WITH_TIME_ZONE approved_at
        BOOLEAN is_current
        DATE next_review_date
        TIMESTAMP_WITH_TIME_ZONE review_soon_sent_at
        TIMESTAMP_WITH_TIME_ZONE review_over_sent_at
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
    }
    scenario_field_flags {
        UUID scenario_id FK
        VARCHAR section_code
        VARCHAR field_name
        VARCHAR flag
        VARCHAR note
        UUID set_by FK
        TIMESTAMP_WITH_TIME_ZONE set_at
        UUID id PK
    }
    scenario_gaps {
        UUID scenario_id FK
        UUID gap_type_id FK
        UUID criterion_id FK
        TEXT description
        TEXT cause
        TEXT impact
        VARCHAR severity
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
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
    scenario_recommendations {
        UUID scenario_id FK
        VARCHAR recommendation
        UUID priority_id FK
        UUID merge_with_id FK
        TEXT justification
        BOOLEAN is_demo
        UUID id PK
        TIMESTAMP_WITH_TIME_ZONE created_at
        TIMESTAMP_WITH_TIME_ZONE updated_at
        TIMESTAMP_WITH_TIME_ZONE archived_at
        INTEGER version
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
    section_verifications {
        UUID scenario_id PK
        VARCHAR section_code PK
        UUID verified_by FK
        TIMESTAMP_WITH_TIME_ZONE verified_at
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
        VARCHAR preferred_language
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
    workflow_history {
        UUID scenario_id FK
        VARCHAR action
        VARCHAR from_status
        VARCHAR to_status
        UUID user_id FK
        TEXT comment
        INTEGER completeness_pct
        TIMESTAMP_WITH_TIME_ZONE occurred_at
        UUID id PK
    }
    scenarios ||--o{ approvals : "scenario_id"
    users ||--o{ approvals : "approved_by"
    users ||--o{ approvals : "revoked_by"
    assignments ||--o{ assignment_sections : "assignment_id"
    scenarios ||--o{ assignments : "scenario_id"
    users ||--o{ assignments : "assignee_id"
    scenarios ||--o{ attachments : "scenario_id"
    reference_data ||--o{ attachments : "document_type_id"
    users ||--o{ audit_logs : "user_id"
    departments ||--o{ departments : "parent_id"
    evaluation_criteria ||--o{ evaluation_criteria_versions : "criterion_id"
    evaluation_criteria_sets ||--o{ evaluation_criteria_versions : "set_no"
    scenario_evaluations ||--o{ evaluation_scores : "evaluation_id"
    evaluation_criteria_versions ||--o{ evaluation_scores : "criterion_version_id"
    users ||--o{ evaluation_scores : "evaluated_by"
    scenarios ||--o{ improvement_opportunities : "scenario_id"
    scenario_gaps ||--o{ improvement_opportunities : "gap_id"
    reference_data ||--o{ improvement_opportunities : "priority_id"
    attachments ||--o{ improvement_opportunities : "attachment_id"
    kpi_definitions ||--o{ kpi_records : "kpi_id"
    users ||--o{ kpi_records : "recorded_by"
    users ||--o{ notifications : "user_id"
    reference_data ||--o{ reference_data : "parent_id"
    scenarios ||--o{ review_comments : "scenario_id"
    users ||--o{ review_comments : "resolved_by"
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
    scenarios ||--o{ scenario_files : "scenario_id"
    reference_data ||--o{ scenario_files : "file_type_id"
    scenarios ||--o{ scenario_evaluations : "scenario_id"
    evaluation_criteria_sets ||--o{ scenario_evaluations : "set_no"
    users ||--o{ scenario_evaluations : "approved_by"
    scenarios ||--o{ scenario_field_flags : "scenario_id"
    users ||--o{ scenario_field_flags : "set_by"
    scenarios ||--o{ scenario_gaps : "scenario_id"
    reference_data ||--o{ scenario_gaps : "gap_type_id"
    evaluation_criteria ||--o{ scenario_gaps : "criterion_id"
    scenarios ||--o{ scenario_impact_records : "scenario_id"
    scenarios ||--o{ scenario_objectives : "scenario_id"
    scenarios ||--o{ scenario_recommendations : "scenario_id"
    reference_data ||--o{ scenario_recommendations : "priority_id"
    scenarios ||--o{ scenario_recommendations : "merge_with_id"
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
    scenarios ||--o{ section_verifications : "scenario_id"
    users ||--o{ section_verifications : "verified_by"
    users ||--o{ user_roles : "user_id"
    roles ||--o{ user_roles : "role_id"
    users ||--o{ user_roles : "assigned_by"
    users ||--o{ user_sessions : "user_id"
    departments ||--o{ users : "department_id"
    scenarios ||--o{ workflow_history : "scenario_id"
    users ||--o{ workflow_history : "user_id"
    reference_data ||--o{ scenarios : "priority_id"
    scenarios ||--o| scenario_requests : "scenario_id"
    users ||--o{ scenario_requests : "study_by"
    users ||--o{ scenario_requests : "decided_by"
    scenarios ||--o{ scenario_stage_history : "scenario_id"
    users ||--o{ scenario_stage_history : "user_id"
    scenarios ||--o{ scenario_meetings : "scenario_id"
    scenario_meetings ||--o| scenario_meetings : "replaces_id"
    attachments ||--o{ scenario_meetings : "minutes_att_id"
    improvement_opportunities ||--o{ scenario_meetings : "change_req_id"
    scenarios ||--o{ scenario_plans : "scenario_id"
    scenario_plans ||--o{ scenario_plan_phases : "plan_id"
    users ||--o{ scenario_plan_phases : "responsible_id / tested_by"
    attachments ||--o{ scenario_plan_phases : "attachment_id"
    scenarios ||--o{ scenario_handovers : "scenario_id"
    departments ||--o{ scenario_handovers : "receiving_dept_id"
    scenario_meetings ||--o{ scenario_handovers : "acceptance_mtg_id"
    attachments ||--o{ scenario_handovers : "minutes_att_id"
    scenarios ||--o{ scenario_versions : "scenario_id"
    scenario_handovers ||--o{ scenario_versions : "handover_id"
    attachments ||--o{ scenario_scenes : "image_att_id"
    scenarios ||--o{ srs_documents : "scenario_id"
    srs_documents ||--o| srs_documents : "based_on_id"
    scenario_meetings ||--o| srs_documents : "approval_mtg_id"
    attachments ||--o{ srs_documents : "minutes_att_id"
    users ||--o{ srs_documents : "approved_by / last_edit_by"
    improvement_opportunities ||--o{ srs_documents : "change_req_id"
    srs_documents ||--o{ srs_sections : "srs_id"
    srs_documents ||--o{ srs_scenes : "srs_id"
    attachments ||--o{ srs_scenes : "image_att_id"
    improvement_opportunities ||--o{ change_req_history : "change_req_id"
    users ||--o{ change_req_history : "user_id"
    reference_data ||--o{ improvement_opportunities : "requesting_entity_id"
    scenario_recommendations ||--o{ improvement_opportunities : "recommendation_id"
    improvement_opportunities ||--o{ scenario_plans : "change_req_id"
    improvement_opportunities ||--o{ scenario_handovers : "change_req_id"
    improvement_opportunities ||--o{ scenario_versions : "change_req_id"
    change_req_history {
        UUID id PK
        UUID change_req_id FK
        VARCHAR from_status
        VARCHAR to_status
        VARCHAR action
        TEXT reason
        UUID user_id FK
        TIMESTAMP_WITH_TIME_ZONE occurred_at
    }
    scenario_requests {
        UUID scenario_id PK
        DATE request_date
        DATE desired_date
        VARCHAR decision
        UUID decided_by FK
        DATE review_date "0011: review date of a deferral"
    }
```

> **2.0.0 – التذكيرات والتقويم (ترحيل `0011`):** عمود واحد جديد `scenario_requests.review_date` (DATE، اختياري): تاريخ مراجعة الطلب المؤجل. لا جداول أو علاقات جديدة؛ إعدادات مدد التذكير صفوف في `system_settings` (المجموعة `reminders`)، والتذكيرات صفوف في `notifications`.
