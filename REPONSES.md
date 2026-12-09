# TP - Déploiement continu (CD) d'une API FastAPI sur OpenShift

- Dépôt : https://github.com/cikram/python-fastapi-app
- Application (HTTPS) : https://fastapi-route-cikram-dev.apps.rm2.thpm.p1.openshiftapps.com
- Namespace OpenShift : `cikram-dev`
- Image Docker Hub : `cikram/fastapi-app`

## Livrables

| # | Livrable | Preuve |
|---|----------|--------|
| 1 | Run CD vert (Build & Push → Terraform → Kubernetes) | https://github.com/cikram/python-fastapi-app/actions/runs/48253215526 |
| 2 | Rollout Status : successfully rolled out | même run, job Kubernetes, étape Rollout Status (capture) |
| 3 | Pods Running et URL HTTPS | capture console OpenShift + URL ci-dessus |
| 4 | Tableau avant/après, CI rouge et CD ignoré | tableau ci-dessous, CI : https://github.com/cikram/python-fastapi-app/actions/runs/48281070913 , CD skipped : https://github.com/cikram/python-fastapi-app/actions/runs/48281136066 |
| 5 | Expérience B : plan `1 to change` et titre `api-ikram` | https://github.com/cikram/python-fastapi-app/actions/runs/48282924618 , `openapi.json` contient `"title":"api-ikram"` |
| 6 | State persistant | `oc get secrets -n cikram-dev \| grep tfstate` (capture) et plan `No changes` : https://github.com/cikram/python-fastapi-app/actions/runs/48253215526 |
| 7 | Partie 9 : pod en erreur, appli disponible, retour arrière | échec : https://github.com/cikram/python-fastapi-app/actions/runs/48283596923 , retour arrière automatique : https://github.com/cikram/python-fastapi-app/actions/runs/48285214309 |

## Résultats observés

| Partie | Résultat |
|--------|----------|
| 2 - Image en local | `docker build` puis `docker run` : `curl localhost:8000/` renvoie `{"message":"Bonjour de Ikram - version 2"}` et `/health` renvoie `{"ok":true}` |
| 5.5 - Terraform sans state | re-run du CD : `Error: configmaps "fastapi-config" already exists` (https://github.com/cikram/python-fastapi-app/actions/runs/48252021625/attempts/2) |
| 5.6 - State persistant | deux re-runs verts, plan : `No changes. Your infrastructure matches the configuration.` (https://github.com/cikram/python-fastapi-app/actions/runs/48288423123) |
| 7.1 - Route sans TLS | `http://<HOST>/` répond, `https://<HOST>/docs` affiche « Application is not available » |
| 7.2 - Route TLS edge | `http://<HOST>/docs` redirige vers HTTPS, Swagger s'affiche, `/medicine` en ligne |
| 8.3 - Expérience B | plan : `~ "APP_NAME" = "fastapi-starter" -> "api-ikram"`, `Plan: 0 to add, 1 to change, 0 to destroy.` ; `openapi.json` : `"title":"api-ikram"` |
| 9.1 - Version cassée | CI verte, CD : Rollout Status échoue après 2 min 0 s (timeout 120 s), l'application répond toujours |
| 9.4 - Retour arrière automatique | job Kubernetes rouge, étape « Retour arrière automatique en cas d'échec » réussie |

## Partie 8 - Relevé avant / après (expérience A)

| Élément | Commande | Avant | Après |
|---------|----------|-------|-------|
| Message de l'API | `curl https://<HOST>/` | `{"message":"the server is now active"}` | `{"message":"Bonjour de Ikram - version 2"}` |
| Tag de l'image | `oc get deployment fastapi-deployment -n cikram-dev -o jsonpath='{.spec.template.spec.containers[0].image}'` | `cikram/fastapi-app:c961692` | `cikram/fastapi-app:0335a6d` |
| Noms des pods | `oc get pods -n cikram-dev` | `fastapi-deployment-6665c54b98-6b56x`, `fastapi-deployment-6665c54b98-g84n2` | `fastapi-deployment-686f6f58f4-lv5jh`, `fastapi-deployment-686f6f58f4-nnq7d` |
| Historique des révisions | `oc rollout history deployment/fastapi-deployment -n cikram-dev` | révisions 1 à 3 | révisions 1 à 4 |

## Réponses aux questions

**Q1.** Un cluster kind est créé dans le runner puis détruit à la fin du job. Il n'a pas d'URL publique et ne dure pas, on ne peut donc pas voir l'application en ligne ni constater qu'un nouveau push la met à jour dans le temps.

**Q2.** Le kubeconfig contient un token qui donne accès au cluster : dans le dépôt il serait visible dans l'historique Git, et l'Environment `production` le réserve aux seuls jobs de déploiement. Un secret est chiffré et masqué dans les logs, une variable est en clair et sert aux valeurs non sensibles comme le namespace.

**Q3.** Les dépendances changent rarement, le code souvent. En copiant `requirements.txt` et en installant avant de copier `app/`, Docker réutilise la couche `pip install` en cache tant que les dépendances ne changent pas, et le build est beaucoup plus rapide.

**Q4.** En root, une faille dans l'application donne tous les droits dans le conteneur et facilite une évasion vers le nœud. OpenShift refuse par défaut les conteneurs root et les lance avec un UID aléatoire non privilégié (SCC `restricted-v2`).

**Q5.** Le job `k8s-validate` (kubeconform) l'arrête dans la CI. L'erreur est trouvée en quelques secondes, avant toute publication d'image ou modification du cluster, au lieu de faire échouer un déploiement en production.

**Q6.** `head_sha` fixe le commit exact qui a passé la CI. Sans lui, le checkout prendrait le dernier commit de `main` : si un second push arrive pendant le CD, on déploierait un code qui n'a pas encore été testé.

**Q7.** Le tag SHA identifie de façon unique et immuable le commit déployé : on sait exactement ce qui tourne et on peut revenir à une version précise. `latest` est déplacé à chaque build et ne permet ni traçabilité ni retour arrière fiable.

**Q8.** L'étape `id: meta` écrit `sha_short` dans `$GITHUB_OUTPUT` et les autres étapes la lisent via `steps.meta.outputs.sha_short`. Le job l'expose dans `outputs: image_tag`, et un job qui déclare `needs: [docker-build-push]` la lit avec `needs.docker-build-push.outputs.image_tag`.

**Q9.** `terraform validate` vérifie seulement la syntaxe et la cohérence des fichiers, sans contacter le cluster. `terraform plan` compare la configuration à l'état réel : c'est lui qui a besoin d'accéder au cluster (et au state).

**Q10.** Dans un robot personne ne peut taper `yes`, `apply` attendrait indéfiniment sans `-auto-approve`. Le garde-fou est `plan -out=tfplan` : `apply tfplan` applique exactement le plan calculé et affiché, rien d'autre.

**Q11.** Au premier run, Terraform a créé la ConfigMap et l'a noté dans `terraform.tfstate` sur le runner, qui a ensuite été détruit. Au second run le state était vide, Terraform a voulu recréer la ConfigMap et le cluster a répondu `already exists`. Le state contient la liste des ressources gérées avec leurs identifiants et attributs.

**Q12.** Il est stocké dans un Secret Kubernetes du namespace (`tfstate-default-fastapi-state`) grâce au backend `kubernetes`. Il ne faut jamais le committer car il peut contenir des données sensibles en clair et serait vite désynchronisé, d'où `*.tfstate`, `tfplan` et `.terraform/` dans le `.gitignore`.

**Q13.** La readinessProbe dit si le pod peut recevoir du trafic, la livenessProbe s'il est encore vivant (sinon il est redémarré). C'est la readinessProbe qui empêche un pod défectueux de recevoir du trafic pendant une mise à jour.

**Q14.** `maxUnavailable: 0` interdit d'arrêter un ancien pod tant qu'un nouveau n'est pas prêt. Les utilisateurs ont toujours au moins le nombre de pods prévu : la mise à jour se fait sans coupure.

**Q15.** Un job ne peut lire les outputs que des jobs listés directement dans son `needs`. Même si l'ordre est déjà garanti par `terraform-infra`, il faut `docker-build-push` dans `needs` pour lire `needs.docker-build-push.outputs.image_tag`.

**Q16.** Le Service est une adresse interne stable qui répartit le trafic entre les pods, à l'intérieur du cluster. La Route expose ce Service à l'extérieur avec une URL publique : la Route a besoin du Service pour trouver les pods.

**Q17.** La première Route n'avait pas de bloc `tls` : le routeur savait servir HTTP mais n'avait aucune configuration HTTPS pour cet hôte, il répondait donc « Application is not available ». Le problème venait de la Route, pas des pods.

**Q18.** Le CD est déclenché par `workflow_run` à chaque fin de la CI, même en échec, donc un run apparaît. La ligne `if: ${{ github.event.workflow_run.conclusion == 'success' }}` fait ignorer le premier job, et les suivants sont ignorés à cause de `needs`.

**Q19.** Une application lit ses variables d'environnement au démarrage du conteneur. Modifier la ConfigMap ne change rien aux pods déjà lancés : le titre change seulement quand les nouveaux pods démarrent avec la nouvelle valeur.

**Q20.** Si aucun nouveau pod n'est prêt avant 120 s, `rollout status` échoue et le job devient rouge. Les utilisateurs ne voient rien car, avec la readinessProbe et `maxUnavailable: 0`, le pod défectueux ne reçoit jamais de trafic et les anciens pods restent en service.

**Q21.** `oc rollout undo` corrige seulement le cluster, le code fautif reste dans Git et serait redéployé au prochain push. Il faut corriger la source de vérité avec `git revert` puis `git push`.
