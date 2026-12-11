## Kubernetes et monitoring (Student 5)

L'application tourne dans un cluster Kubernetes local (Minikube, pilote Docker). Les fichiers de déploiement sont dans le dossier `k8s/`.

### Fichiers du dossier `k8s/`

| Fichier | Contenu |
|---|---|
| `configmap.yaml` | Configuration non secrète (`INFERENCE_URL`, `MODEL_PATH`) |
| `db-init-configmap.yaml` | Script SQL qui crée la table `predictions` |
| `postgres.yaml` | PVC `db-pvc`, Deployment `db`, Service `db` (port 5432) |
| `inference.yaml` | Deployment et Service `inference` (port 8001) |
| `api.yaml` | Deployment et Service `api` (port 8000, NodePort) |
| `create-secret.sh` | Crée le Secret `mlops-secret` avec un mot de passe aléatoire |
| `examples/secret.example.yaml` | Exemple de Secret avec de fausses valeurs (jamais appliqué) |

Les Deployments et les conteneurs s'appellent `api`, `inference` et `db`. Le stage Deploy de Jenkins utilise ces noms.

### Prérequis

Docker, `kubectl` et Minikube installés.

### Déploiement depuis zéro

```bash
minikube start --driver=docker
./k8s/create-secret.sh
kubectl apply -f k8s/
kubectl get pods,svc,pvc
```

Le script `create-secret.sh` crée le mot de passe de la base dans le cluster. Il n'est jamais écrit dans le dépôt. Les 3 pods doivent passer à `1/1 Running` en 1 à 2 minutes (le pod `api` peut redémarrer une fois pendant que la base démarre).

Le dossier `k8s/examples/` n'est pas appliqué, car `kubectl apply -f k8s/` ne lit pas les sous-dossiers.

### Tester l'application

```bash
kubectl port-forward service/api 8000:8000
curl http://localhost:8000/health
curl -X POST http://localhost:8000/predict -H "Content-Type: application/json" -d '{"features": [5.1, 3.5, 1.4, 0.2]}'
```

Vérifier que la prédiction est enregistrée dans PostgreSQL :

```bash
kubectl exec -it deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, label FROM predictions;"
```

### Images et mise à jour

Les images viennent de Docker Hub : `hadjersilmi0000/mlops-api:<tag>` et `hadjersilmi0000/mlops-inference:<tag>`, avec le tag égal aux 7 premiers caractères du commit Git. Jenkins met à jour le déploiement ainsi :

```bash
kubectl set image deployment/api api=hadjersilmi0000/mlops-api:<tag>
kubectl set image deployment/inference inference=hadjersilmi0000/mlops-inference:<tag>
kubectl rollout status deployment/api --timeout=120s
kubectl rollout status deployment/inference --timeout=120s
```

Kubernetes remplace les pods un par un (mise à jour progressive). Si le rollout échoue, le stage Jenkins échoue.

### Sondes et ressources

`api` et `inference` ont une sonde de disponibilité (readiness) et une sonde de vie (liveness) sur `/health`. Chaque conteneur a des requêtes et des limites de CPU et de mémoire.

### Scalabilité et récupération

```bash
kubectl scale deployment api --replicas=2
kubectl get pods -o wide
kubectl delete pod <nom-du-pod-api>
kubectl get pods
```

Après la suppression, le Deployment crée automatiquement un nouveau pod.

### Persistance des données

La base utilise un volume persistant (PVC `db-pvc`, 1Gi). Les prédictions restent après la suppression du pod de la base :

```bash
kubectl delete pod -l app=db
kubectl exec -it deploy/db -- psql -U mlops_user -d mlops_db -c "SELECT id, label FROM predictions;"
```

### Monitoring de base

```bash
minikube addons enable metrics-server
kubectl top pods
kubectl top nodes
kubectl logs deploy/api --tail=20
kubectl describe pod -l app=api
```

### Sécurité

Aucun mot de passe, token ni kubeconfig n'est commité. Le Secret réel est créé dans le cluster avec `create-secret.sh`.

### Arrêt et nettoyage

```bash
kubectl delete -f k8s/
minikube stop
```
