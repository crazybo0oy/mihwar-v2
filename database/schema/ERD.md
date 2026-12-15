# مخطط قاعدة البيانات (ERD)

> مولد آليا. يعرض في GitHub وأي محرر يدعم Mermaid.
> أعمدة التتبع (created_by/updated_by/archived_by → users) محذوفة من الرسم للوضوح.

```mermaid
erDiagram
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
    users ||--o{ audit_logs : "user_id"
    departments ||--o{ departments : "parent_id"
    users ||--o{ notifications : "user_id"
    reference_data ||--o{ reference_data : "parent_id"
    roles ||--o{ role_permissions : "role_id"
    permissions ||--o{ role_permissions : "permission_id"
    users ||--o{ role_permissions : "granted_by"
    users ||--o{ user_roles : "user_id"
    roles ||--o{ user_roles : "role_id"
    users ||--o{ user_roles : "assigned_by"
    users ||--o{ user_sessions : "user_id"
    departments ||--o{ users : "department_id"
```
