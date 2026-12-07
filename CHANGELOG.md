
## Architecture at a glance

Different entry points, one unified execution engine.

Whether an application is launched through the CLI, the graphical interface, or Steam, Proton-Autogen centralizes execution orchestration, runtime selection, configuration management, prefix handling, and lifecycle tracking.

```mermaid
flowchart TB
    subgraph ENTRY["Application Entry Points"]
        CLI["CLI"]
        UX["Graphical UX"]
        STEAM["Steam"]
    end

    CORE["Proton-Autogen Core<br/>Execution Orchestrator"]

    subgraph SERVICES["Centralized Management"]
        CONFIG["Configuration Management"]
        PREFIX["Prefix Management"]
        RUNTIME["Runtime Selection<br/>Wine / Proton"]
        TRACK["Execution & Lifecycle Tracking"]
    end

    APP["Windows Application"]

    CLI --> CORE
    UX --> CORE
    STEAM --> CORE

    CORE --> CONFIG
    CORE --> PREFIX
    CORE --> RUNTIME
    CORE --> TRACK

    CONFIG --> APP
    PREFIX --> APP
    RUNTIME --> APP
    APP --> TRACK

    style CORE fill:#2563eb,color:#fff,stroke:#1d4ed8
    style APP fill:#15803d,color:#fff,stroke:#166534
```
