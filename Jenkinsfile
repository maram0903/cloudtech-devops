// Pipeline de déploiement continu (CDC §10.2, étape « CD Jenkins »).
// La CI GitHub Actions a déjà testé, scanné et publié les images avec le tag = SHA du commit.
// Ce pipeline applique les manifests Kubernetes sur le cluster cible et vérifie la santé des pods.
pipeline {
    agent any

    parameters {
        string(name: 'IMAGE_TAG', defaultValue: '', description: 'Tag GHCR à déployer (SHA du commit validé)')
        string(name: 'REGISTRY_OWNER', defaultValue: 'maram0903', description: 'Propriétaire du registre GHCR')
    }

    options {
        timeout(time: 20, unit: 'MINUTES')
        disableConcurrentBuilds()
    }

    stages {
        stage('Vérifications') {
            steps {
                script {
                    if (!params.IMAGE_TAG?.trim()) { error('IMAGE_TAG est obligatoire') }
                }
                sh 'kubectl version --client && kubectl cluster-info'
                // Dapr doit être installé sur le cluster (dapr init -k, voir k8s/README.md)
                sh 'kubectl get crd components.dapr.io configurations.dapr.io resiliencies.dapr.io'
            }
        }

        stage('Manifests') {
            steps {
                // Remplace le propriétaire du registre et le tag des images par ceux du commit validé
                sh '''
                    cd k8s/base
                    for svc in auth-service admin-service employee-service project-service monitoring-service incident-service notification-service reporting-service frontend; do
                        kustomize edit set image cloudtech360/${svc}=ghcr.io/${REGISTRY_OWNER}/cloudtech360-${svc}:${IMAGE_TAG}
                    done
                '''
            }
        }

        stage('Déploiement') {
            steps {
                withCredentials([file(credentialsId: 'cloudtech-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'kubectl apply -k k8s/base'
                    sh 'kubectl -n crm rollout status deployment --timeout=5m'
                    sh 'kubectl -n data rollout status statefulset/postgres --timeout=5m'
                }
            }
        }

        stage('Santé') {
            steps {
                withCredentials([file(credentialsId: 'cloudtech-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'kubectl -n crm get pods -o wide'
                    // Les anciens pods se terminent après 45 s (vidange des sidecars Dapr) : ils sont ignorés
                    sh '''
                        bad=$(kubectl -n crm get pods --no-headers | awk '$3 != "Running" && $3 != "Terminating" && $3 != "Completed" {print}')
                        if [ -n "$bad" ]; then echo "$bad"; exit 1; fi
                    '''
                }
            }
        }
    }

    post {
        failure {
            withCredentials([file(credentialsId: 'cloudtech-kubeconfig', variable: 'KUBECONFIG')]) {
                // Retour arrière automatique du dernier déploiement réussi
                sh 'kubectl -n crm rollout undo deployment --all || true'
            }
        }
    }
}
