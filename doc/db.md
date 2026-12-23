# CANgrow Gardening System - Database Schema

## Entity Relationship Diagram

```mermaid
erDiagram
    Node |o--o| Environment : links
    Node |o--o| Plant : links
    Environment ||--o{ EnvironmentHistory : has
    Environment |o--o{ Plant : contains
    Environment |o--o{ Crop : hosts
    Environment ||--o{ CameraLink : monitors
    Crop |o--o{ Plant : groups
    EnvironmentProfile ||--o{ Environment : configures
    EnvironmentProfile ||--o{ EnvironmentHistory : tags
    EnvironmentProfile ||--o{ EnvironmentTarget : defines
    Plant ||--o{ PlantHistory : records
    Plant ||--o{ PlantObservation : observes
    Plant ||--o{ CameraLink : monitors

    Node {
        int id PK
        string hardware_uid
        string node_type
        int can_node_id
        string status
        int last_seen_at
        int created_at
        bool is_active
    }

    Environment {
        int id PK
        int node_id FK
        string name
        string descr
        int environment_profile_id FK
        int sort_order
        int created_at
        bool is_active
    }

    EnvironmentProfile {
        int id PK
        string name
        string descr
        float target_temperature
        float temperature_tolerance
        float target_humidity
        float humidity_tolerance
        int created_at
        bool is_active
    }

    EnvironmentHistory {
        int id PK
        int environment_id FK
        int environment_profile_id FK
        bool light_status
        bool heat_status
        float temperature
        float humidity
        float gas
        int datetime
    }

    EnvironmentTarget {
        int id PK
        int environment_profile_id FK
        int day
        int start_minute
        int end_minute
        string kind
        float value
        float tolerance
        int created_at
        bool is_active
    }

    Plant {
        int id PK
        int node_id FK
        string species
        string name
        int environment_id FK
        int crop_id FK
        bool auto_watering
        int sort_order
        int created_at
        bool is_active
    }

    PlantHistory {
        int id PK
        int plant_id FK
        float soil_moisture
        float soil_temperature
        int datetime
    }

    PlantObservation {
        int id PK
        int plant_id FK
        float height_cm
        string subjective_notes
        int subjective_score
        int created_at
    }

    CameraLink {
        int id PK
        int plant_id FK
        int environment_id FK
        string photo_url
        string video_url
        string descr
        int sort_order
        int created_at
        bool is_active
    }

    Crop {
        int id PK
        string name
        string descr
        string batch_number
        int start_date
        int end_date
        int environment_id FK
        int created_at
        bool is_active
    }
```

## Table Descriptions

### Base Fields
All tables with `created_at`, `updated_at`, and `is_active` inherit from `BaseTable`

All timestamps are epoch **milliseconds** (`int`), set by Python-side
`default_factory`/`onupdate` lambdas rather than by SQLite. History and
observation tables are append-only and therefore skip `BaseTable`; they use a
single `datetime`/`created_at` column instead.

### Environment Models

- **Environment**: Represents the physical growing space (room, tent, etc.)
  - Inherits: `created_at`, `updated_at`, `is_active`
  - Optionally links to an `EnvironmentProfile` via `environment_profile_id`
  
- **EnvironmentProfile**: Reusable configuration templates for environment settings (e.g., "Seedling", "Growth Stage")
  - Inherits: `created_at`, `updated_at`, `is_active`
  - Holds the profile-level temperature and humidity targets and tolerances
    used when no scheduled band covers the current moment
  - Tolerance defaults are 3 °C and 5 % RH until a more advanced editor exists

- **EnvironmentHistory**: Time-series records of actual environmental conditions
  - No inheritance - uses `datetime` field for timestamps
  - Optionally records the active `environment_profile_id`

- **EnvironmentTarget**: A band in the repeating weekly schedule
  - Inherits: `created_at`, `updated_at`, `is_active`
  - `day` is 0 (Monday) through 6 (Sunday); times are minutes from midnight
  - Bands never cross midnight; split them into two rows
  - `kind` is `light`, `temperature`, or `humidity`
  - `light` bands switch lights on while present (`value=1.0`)
  - `temperature` and `humidity` bands override the profile target; a null
    `tolerance` inherits the profile tolerance

### Plant Models

- **Plant**: Individual plant monitoring nodes with sensors
  - Inherits: `created_at`, `updated_at`, `is_active`
  - Optionally belongs to one Crop via `crop_id`
  - Uses `environment_id` only when it is **not** in a crop. A plant must never
    have both: when `crop_id` is set, its environment is the crop's
    `environment_id` and the plant's own field is null
  - Uncropped plants may be unplaced (`environment_id` null)
  
- **PlantHistory**: Time-series sensor data for soil conditions
  - No inheritance - uses `datetime` field for timestamps
  
- **PlantObservation**: Manual observations and subjective assessments
  - Uses `created_at` but doesn't inherit from BaseTable

### Crop Models

- **Crop**: A batch of plants grown together at the same time
  - Inherits: `created_at`, `updated_at`, `is_active`
  - Uses `start_date`/`end_date` for the batch lifetime and `batch_number` as an
    external reference
  - Optionally placed in one Environment via `environment_id`
  - Groups plants through `Plant.crop_id`; a plant belongs to at most one crop
  - Authoritative location for its plants: assigning a plant to a crop clears
    the plant's own `environment_id`, and moving the crop moves the plants
  - Deleting a crop is a soft delete; `deletePlants` defaults to `false`
    (detach member plants, leaving them unplaced) and `true` soft-deletes them
    instead
  - Growth stages, biological targets, and watering settings are not modelled
    yet

### Miscellaneous

- **CameraLink**: IP camera references for environments or specific plants
  - Inherits: `created_at`, `updated_at`, `is_active`
  - Supports both photo and video URLs