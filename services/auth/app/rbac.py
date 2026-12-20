"""Référentiel RBAC : permissions et rôles par défaut (source de vérité du seed)."""

PERMISSIONS: dict[str, str] = {
    "users:read": "Consulter les comptes utilisateurs",
    "users:manage": "Créer, modifier et désactiver des comptes",
    "roles:manage": "Modifier les permissions des rôles",
    "departments:read": "Consulter les départements",
    "departments:manage": "Gérer les départements",
    "settings:manage": "Modifier les paramètres généraux et les règles SLA",
    "audit:read": "Consulter le journal d'audit",
    "employees:read": "Consulter les fiches employés et équipes",
    "employees:write": "Créer et modifier les fiches employés, équipes et compétences",
    "projects:read": "Consulter les projets et tâches",
    "projects:write": "Gérer les projets, tâches et affectations",
    "tasks:update": "Mettre à jour l'état de ses propres tâches",
    "monitoring:read": "Consulter la supervision et les alertes",
    "monitoring:write": "Gérer les services supervisés, mesures et alertes",
    "incidents:read": "Consulter les incidents",
    "incidents:write": "Créer, commenter et faire évoluer les incidents",
    "incidents:assign": "Assigner ou prendre en charge un incident",
    "notifications:read": "Consulter ses notifications",
    "notifications:broadcast": "Diffuser une notification à un rôle",
    "reports:read": "Consulter les rapports et indicateurs",
}

ROLES: dict[str, dict] = {
    "admin": {
        "label": "Administrateur",
        "description": "Gère les comptes, rôles, permissions, départements, paramètres et l'audit.",
        "permissions": list(PERMISSIONS.keys()),
    },
    "manager": {
        "label": "Responsable / Manager",
        "description": "Suit les équipes, projets, tâches et indicateurs de son périmètre.",
        "permissions": [
            "users:read", "departments:read", "employees:read", "employees:write",
            "projects:read", "projects:write", "tasks:update", "monitoring:read",
            "incidents:read", "notifications:read", "reports:read",
        ],
    },
    "technician": {
        "label": "Technicien IT",
        "description": "Consulte les alertes, prend en charge et fait évoluer les incidents.",
        "permissions": [
            "departments:read", "employees:read", "projects:read", "tasks:update",
            "monitoring:read", "monitoring:write", "incidents:read", "incidents:write",
            "incidents:assign", "notifications:read", "reports:read",
        ],
    },
    "employee": {
        "label": "Employé",
        "description": "Consulte son profil, ses affectations, ses tâches et ses notifications.",
        "permissions": ["departments:read", "tasks:update", "notifications:read"],
    },
}
