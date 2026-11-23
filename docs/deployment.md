# GitHub Actions and deployment

The repository is prepared for GitHub; no remote repository, registry push, or production deployment has been performed.

## CI

`.github/workflows/ci.yml` runs on pull requests and pushes to `main`: locked Python dependencies, API tests, frontend tests/build, and both Docker image builds. Set branch protection to require these jobs after pushing to GitHub.

## Release images

`.github/workflows/publish.yml` runs manually or for a `v*` tag. It runs the tests/build first, logs into GHCR with the built-in `GITHUB_TOKEN`, and publishes:

- `ghcr.io/<owner>/<repository>-backend:<commit-sha>`
- `ghcr.io/<owner>/<repository>-frontend:<commit-sha>`

The repository's Actions settings must allow package writes. No personal access token is needed for publication. The notebook model is never baked into either image. Tags identify the exact release commit.

## Deployment target

Hosting has not been selected, so no provider-specific credentials or deployment commands are assumed. On a Docker-capable server, use `compose.yaml` or replace each `build` with its released `image` reference. Mount your trusted model at `/app/models/skill_classifier.joblib`. Set a TLS reverse proxy/load balancer in front of port 8080, and restrict direct backend access. Choose authentication and request throttling appropriate to the audience before public exposure. If deploying private GHCR images, configure read access on the host.

Keep the service DNS name `backend` for the frontend Nginx proxy, or update `frontend/nginx.conf`. Use `/api/health` for process health, `/api/ready` for traffic readiness once the real model is installed. Run a known validation skill against `/api/analyze` after each deployment, then retain the prior image SHA/model pair for rollback.

A future deployment job can depend on successful image publication and use a GitHub Environment for host-specific credentials and release controls. The current workflow publishes images; it does not claim to deploy a running application.

## Instructor-provided reading

The two tutorials illustrate different deployment paths; neither requires changing this project's React/FastAPI architecture.

- [Deploying Your First Machine Learning Model](https://www.kdnuggets.com/deploying-your-first-machine-learning-model) packages a fitted preprocessing/classification pipeline, exposes predictions through Gradio, and hosts it on Hugging Face Spaces. The useful parallel here is preserving the fitted pipeline as one artifact and testing inference through the interface. This project already loads the notebook's fitted pipeline and tests serialized-model inference; its UI is React rather than Gradio.
- [Deploying Your Machine Learning Model to Production in the Cloud](https://www.kdnuggets.com/deploying-your-ml-model-to-production-in-the-cloud) uses S3 and SageMaker and separates model loading, input parsing, prediction, and output formatting. Those responsibilities are already represented by `ModelService`, upload validation/preprocessing, and the FastAPI response. SageMaker would be an optional future hosting choice, requiring account configuration and an adapter; it is not necessary for the current container deployment.

These are 2023 tutorials. Treat their provider-specific setup, instance choices, and dependency examples as illustrative rather than copying them into the current deployment. No cloud resources are provisioned by this repository.
