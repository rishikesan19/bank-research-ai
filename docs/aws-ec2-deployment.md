# AWS EC2 deployment guide

This guide deploys BankResearch AI to one Ubuntu EC2 instance. It is a portfolio-grade,
production-style setup, not a highly available or regulated financial production platform.

## 1. Prepare AWS

In the AWS console, select **Europe (London) `eu-west-2`** and launch an instance with:

- Ubuntu Server 24.04 LTS, 64-bit x86
- `t3.medium` initially
- 40–50 GB gp3 root storage
- an existing or new SSH key pair whose private key you can protect

Create a security group with only these inbound rules:

| Port | Source | Purpose |
|---:|---|---|
| 22 | the administrator's current public IP `/32` | SSH |
| 80 | `0.0.0.0/0`, `::/0` | HTTP and Certbot validation |
| 443 | `0.0.0.0/0`, `::/0` | HTTPS |

Do **not** open 8000, 8501, 6333, 6334, or 6379. Compose binds the application ports to
loopback, while Qdrant and Redis remain inside the private Docker network.

Allocate an Elastic IP under **EC2 > Network & Security > Elastic IP addresses**, then associate
it with the instance. An allocated public IPv4 address may incur charges, including while it is
unused.

## 2. Create the Bedrock IAM role

1. Open **IAM > Policies**, create a JSON policy from
   `deployment/aws/bedrock-iam-policy.example.json`, and replace every placeholder.
2. Use `eu-west-2` for `<region>` and the exact configured chat and embedding model IDs.
3. Replace `<inference-profile-arn-if-used>` with the selected inference profile ARN, or remove
   that list item when no inference profile is used.
4. Review the resources required by the selected Bedrock model and region before saving.
5. Create an IAM role for the **EC2** service and attach only this policy.
6. Select the instance, choose **Actions > Security > Modify IAM role**, and attach the role.

Do not create or copy AWS access keys. With `AWS_PROFILE=` blank, boto3 uses its standard
credential-provider chain and obtains temporary credentials from the attached EC2 role.

## 3. Configure Cloudflare DNS

Before requesting a certificate, create this record in the Cloudflare DNS dashboard:

| Field | Value |
|---|---|
| Type | `A` |
| Name | `bankresearch` |
| IPv4 address | the EC2 Elastic IP |
| TTL | Auto |
| Proxy status | **DNS only** initially |

The resulting hostname is `bankresearch.rishikesan.dev`. Wait until public DNS resolves to the
Elastic IP. `.dev` is HSTS-preloaded, so browsers require HTTPS; command-line HTTP checks can
still be useful before the certificate exists. Cloudflare proxying is optional and may be enabled
after origin HTTPS works.

## 4. Connect and install host software

Protect the downloaded key, then connect (the default Ubuntu user is `ubuntu`):

```bash
chmod 400 /path/to/key.pem
ssh -i /path/to/key.pem ubuntu@<EC2-ELASTIC-IP>
```

Install Git, Nginx, Certbot, and prerequisites:

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y git nginx certbot python3-certbot-nginx ca-certificates curl
```

Install Docker Engine and the Compose plugin from Docker's official Ubuntu repository:

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Sign out and reconnect so Docker group membership takes effect, then verify:

```bash
docker --version
docker compose version
sudo systemctl enable docker
sudo systemctl enable nginx
```

Membership in the Docker group grants root-equivalent control of the host; grant it only to
trusted administrators.

## 5. Clone and configure BankResearch AI

```bash
git clone <repository-url> bank-research-ai
cd bank-research-ai
cp .env.production.example .env.production
nano .env.production
```

Generate a key in a separate terminal or copy the result directly into `API_KEY=`:

```bash
openssl rand -hex 32
```

Set the real Bedrock model IDs. Keep these production values:

```dotenv
APP_ENV=production
API_BASE_URL=http://api:8000
CORS_ORIGINS=["https://bankresearch.rishikesan.dev"]
QDRANT_URL=http://qdrant:6333
REDIS_URL=redis://redis:6379/0
AWS_REGION=eu-west-2
AWS_PROFILE=
```

Do not commit `.env.production`. It contains the shared API key, but must not contain AWS access
keys. The initial Qdrant volume must already be populated before live report questions can return
useful results; large Docling parsing jobs should normally be run locally and ingestion planned
separately because they can exceed a `t3.medium`'s memory.

## 6. Start and inspect the containers

```bash
docker compose -f compose.production.yml config
docker compose -f compose.production.yml build
docker compose -f compose.production.yml up -d
docker compose -f compose.production.yml ps
```

Check the loopback-only API endpoints:

```bash
curl -i http://127.0.0.1:8000/health
curl -i http://127.0.0.1:8000/ready
curl -i http://127.0.0.1:8000/api/v1/companies
```

The first request should return 200. `/ready` returns 503 until Redis, Qdrant, and both model IDs
are ready. The protected catalogue request should return 401 without a key. Test the configured
key without putting it in shell history:

```bash
read -rsp "API key: " BANKRESEARCH_API_KEY
echo
curl -i -H "X-API-Key: ${BANKRESEARCH_API_KEY}" http://127.0.0.1:8000/api/v1/companies
unset BANKRESEARCH_API_KEY
```

View service logs without exposing environment variables:

```bash
docker compose -f compose.production.yml logs --tail=100 api frontend qdrant redis
```

## 7. Install the Nginx site

```bash
sudo cp deployment/nginx/bankresearch.conf /etc/nginx/sites-available/bankresearch
sudo ln -s /etc/nginx/sites-available/bankresearch /etc/nginx/sites-enabled/bankresearch
ls -l /etc/nginx/sites-enabled/default
```

If the final command shows the standard default-site symlink, disable it:

```bash
sudo unlink /etc/nginx/sites-enabled/default
```

Validate and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
curl -i http://bankresearch.rishikesan.dev/health
```

Nginx forwards `/api/`, `/health`, and `/ready` to FastAPI and everything else to Streamlit. The
configuration supports Streamlit WebSockets and disables buffering/caching for API and SSE
responses.

## 8. Obtain and verify HTTPS

The Cloudflare A record must resolve directly to the Elastic IP and remain **DNS only** while the
initial certificate is obtained. Then run:

```bash
sudo certbot --nginx -d bankresearch.rishikesan.dev
sudo nginx -t
sudo systemctl reload nginx
sudo certbot renew --dry-run
```

Verify the site and public checks:

```bash
curl -i https://bankresearch.rishikesan.dev/health
curl -i https://bankresearch.rishikesan.dev/ready
```

Do not commit `/etc/letsencrypt` or certificate/private-key files. After HTTPS works directly at
the origin, Cloudflare proxying may optionally be enabled; it is not required by this deployment.

## 9. Operations

Inspect logs and memory:

```bash
docker compose -f compose.production.yml logs -f --tail=100
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log
free -h
docker stats
```

If memory is consistently insufficient—not just briefly used by Linux filesystem cache—stop the
instance and resize it from `t3.medium` to `t3.large`.

Update and restart the project:

```bash
cd ~/bank-research-ai
git pull --ff-only
docker compose -f compose.production.yml build
docker compose -f compose.production.yml up -d
docker compose -f compose.production.yml ps
```

Stop the application without deleting persistent volumes:

```bash
docker compose -f compose.production.yml down
```

## 10. Weekday EC2 schedule

Amazon EventBridge Scheduler can run the instance Monday–Friday, 09:00–18:00 Europe/London:

1. Create one recurring schedule named `bankresearch-start-weekdays`.
2. Use `cron(0 9 ? * MON-FRI *)`, timezone **Europe/London**, and flexible window **Off**.
3. Target the EC2 `StartInstances` API for this instance.
4. Create `bankresearch-stop-weekdays` with `cron(0 18 ? * MON-FRI *)`, the same timezone, and
   target the EC2 `StopInstances` API.
5. Give the Scheduler execution role only `ec2:StartInstances` and/or `ec2:StopInstances` for the
   selected instance ARN.

Use the Europe/London timezone so daylight-saving transitions are handled. Docker and Nginx must
start at boot, and the Compose services use `restart: unless-stopped`. The app will be unavailable
outside this schedule. Manually stopped Compose services remain stopped until started again.

## 11. Remove resources and charges

When the portfolio environment is no longer needed:

1. Download any data you need from the Qdrant/Redis volumes.
2. Delete both EventBridge schedules.
3. Terminate the EC2 instance.
4. Confirm the EBS volume is deleted; delete it manually if `Delete on termination` was disabled.
5. Disassociate and **release** the Elastic IP.
6. Delete unused security groups, the instance IAM role/policy, and the key pair as appropriate.
7. Check AWS Cost Explorer/Billing for remaining EC2, EBS, public IPv4, and Bedrock charges.

## References

- [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- [EventBridge Scheduler getting started](https://docs.aws.amazon.com/scheduler/latest/UserGuide/getting-started.html)
- [Cloudflare DNS record management](https://developers.cloudflare.com/dns/manage-dns-records/how-to/create-dns-records/)
