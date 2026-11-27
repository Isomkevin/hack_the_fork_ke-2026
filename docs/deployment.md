# Deployment

Mseto Lab is one Python process: `uvicorn mseto.api:app`. It needs Python, the packages in `requirements.txt`, and a writable `data/` folder. It does not need a database, a build step or any secret to run.

| Target | Status |
| --- | --- |
| Local machine | Works. See [development.md](development.md). |
| **Render** | **Deployed and running** at https://mseto-lab.onrender.com |
| AWS EC2 | Documented below, **not yet deployed or tested** (see [AWS EC2](#aws-ec2-not-yet-deployed)). |
| Amazon Bedrock explanations | Optional. Not enabled on Render. |

## Render (live)

### Current configuration

| Setting | Value |
| --- | --- |
| Service name | `mseto-lab` |
| Type | Web service |
| URL | https://mseto-lab.onrender.com |
| Dashboard | https://dashboard.render.com/web/srv-dc4r5uei0phs73baiim0 |
| Source | `https://github.com/Isomkevin/hack_the_fork_ke-2026`, branch `main` |
| Runtime | Python |
| Region | Singapore |
| Plan | Free |
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn mseto.api:app --host 0.0.0.0 --port $PORT` |
| Auto-deploy | Yes, on every push to `main` |
| Environment variables | None set |

The service must bind to `0.0.0.0` and the `$PORT` that Render provides. The start command does both.

### Redeploying

- **Automatically:** push a commit to `main`. Render builds and swaps in the new version.
- **Manually:** open the dashboard and use **Manual Deploy**, or trigger a deploy from the Render CLI or API.

### Verifying a deploy

```bash
curl https://mseto-lab.onrender.com/api/health
# {"ok":true,"version":"0.1.0"}
```

Then open `/` (dashboard) and `/rate` (rating form).

### Creating the service from scratch

1. In the Render dashboard choose **New → Web Service** and connect the GitHub repository.
2. Set **Runtime** to Python, **Branch** to `main`, and pick a region and plan.
3. Set the build and start commands from the table above.
4. Leave **Health Check Path** empty, or set it to `/api/health`.
5. Create the service and wait for the first build to finish.

### Limits of the free plan

- **Sleeps when idle.** After about 15 minutes with no traffic the service spins down. The next request wakes it, which takes about a minute. Open the URL a few minutes before a demo.
- **Slow optimiser.** `/api/optimise` is CPU-bound, and the free plan has little CPU. It took **about 70 seconds per call** when measured on 27 Nov 2026, and it blocks the single worker meanwhile. Plan demos around it: run a design before the audience arrives and show the results, or use a larger plan. Opening `/rate` without a blend in the link triggers the same call.
- **Ephemeral filesystem.** Files written at runtime are lost on every deploy, restart and spin-down.

### Ratings do not persist on Render

Ratings go to `data/ratings.csv` on the instance's local disk. After any deploy, restart or spin-down, the file goes back to whatever is committed in the repository. Ratings submitted through the live rating form are lost.

Options, from least to most work:

1. **Accept it for the demo** (the current choice) and export ratings before redeploying: open `/api/ratings`, save the JSON, and convert the rows back into `data/ratings.csv`.
2. **Attach a Render persistent disk** (paid plan) mounted at a path of your choice, and set `MSETO_RATINGS_PATH` to a file on it.
3. **Move ratings to a database** (for example Render Postgres or Amazon DynamoDB). This needs changes to `mseto/ratings.py`.

### Enabling Bedrock on Render

Add these environment variables in the Render dashboard: `MSETO_BEDROCK_MODEL_ID`, `AWS_REGION`, `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Use credentials for a dedicated IAM user that can only call `bedrock:InvokeModel` / the Converse API. Without them the app uses its deterministic template, and the demo is unaffected.

## AWS EC2 (not yet deployed)

> **Status:** this route has not been run. The IAM user used during the hackathon (`claude-code-bedrock-dev`, account `448214415905`) is limited to Bedrock and cannot launch EC2 instances or read SSM parameters. A user or role with EC2 permissions is needed first. The steps below are the intended procedure and have not been tested end to end.
>
> The hackathon AWS access is time-limited and **expires Sunday 29 Nov at 10:30**. Export your work to GitHub before then.

### What you need

- An AWS account and a user or role that can: launch EC2 instances, create a security group and open an inbound port, and (to look up an AMI) read SSM public parameters or describe images.
- A region. `eu-west-1` is the configured default for the local AWS CLI profile.
- Network access: the instance needs outbound internet to clone the repo and install packages.

### Steps

1. **Launch an instance.** Amazon Linux 2023 or Ubuntu, `t3.micro` or `t3.small`. The default VPC is fine.
2. **Security group.** Allow inbound TCP **8000** from the addresses that should reach the app (for a public demo, `0.0.0.0/0`). Allow TCP 22 only from your own IP, if you use SSH.
3. **Install and run.** Over SSH or EC2 Instance Connect:

   ```bash
   # Amazon Linux 2023 (use apt-get on Ubuntu)
   sudo dnf install -y git python3.11 python3.11-pip

   git clone https://github.com/Isomkevin/hack_the_fork_ke-2026.git
   cd hack_the_fork_ke-2026
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn mseto.api:app --host 0.0.0.0 --port 8000
   ```

4. **Open the app** at `http://<instance-public-ip>:8000`, and the rating form at `http://<instance-public-ip>:8000/rate`.

Check the exact package names for your AMI. Python 3.10 or newer is recommended.

### Keeping it running (systemd)

Create `/etc/systemd/system/mseto.service`:

```ini
[Unit]
Description=Mseto Lab
After=network.target

[Service]
User=ec2-user
WorkingDirectory=/home/ec2-user/hack_the_fork_ke-2026
ExecStart=/home/ec2-user/hack_the_fork_ke-2026/.venv/bin/uvicorn mseto.api:app --host 0.0.0.0 --port 8000
Restart=always
# Optional Bedrock explanations:
# Environment=MSETO_BEDROCK_MODEL_ID=<model id>
# Environment=AWS_REGION=<region>

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now mseto
sudo systemctl status mseto
```

Run **one** uvicorn worker. Ratings are written to a CSV file guarded by an in-process lock, so multiple workers could corrupt it.

### Persistence on EC2

An instance's disk (EBS) survives restarts, so `data/ratings.csv` persists, unlike on Render. It is lost if you terminate the instance. Copy the file off the instance, or commit it to GitHub, before the hackathon access expires.

### HTTPS

The steps above serve plain HTTP on port 8000. For HTTPS, put the app behind an Application Load Balancer with an ACM certificate, or behind Nginx or Caddy on the instance. Phones do not need HTTPS to use the rating form, but a browser may warn on some networks.

## Amazon Bedrock (optional, any host)

| Variable | Purpose |
| --- | --- |
| `MSETO_BEDROCK_MODEL_ID` | A text model enabled in your account and region |
| `AWS_REGION` | Region to call (default `us-east-1`) |

The host also needs AWS credentials (an instance role on EC2, or access keys elsewhere) that allow invoking the model. If anything fails, the app silently falls back to the template. The `explanation_source` field in the `/api/spec` response tells you which was used.

## Environment variables

See [api.md](api.md#environment-variables).

## Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| First request is very slow, then fine (Render) | The free instance was asleep. Wait about a minute and retry. |
| Render deploy fails during build | Open the deploy log in the dashboard. Check that `requirements.txt` installs on Render's Python version. |
| `502` or "no open port detected" (Render) | The app is not listening on `0.0.0.0:$PORT`. Confirm the start command. |
| Ratings disappeared | The Render instance restarted or redeployed. See [Ratings do not persist on Render](#ratings-do-not-persist-on-render). |
| `/api/optimise` is slow or times out | It takes about 70 seconds on the Render free plan. Allow at least 120 seconds, avoid sending several at once, use a larger plan, or reduce `pop_size` and `generations` in `mseto/optimise.py`. |
| "No blend meets all targets" | The targets are too strict for the ingredient data. The message reports the highest PDCAAS reachable. Relax a target. |
| Spec sheet says "Template (deterministic)" although Bedrock is set | The Bedrock call failed (credentials, region, model access) and the app fell back silently. Test the same call with the AWS CLI. |
| Edited a CSV in `data/` but nothing changed | Data is cached in memory. Restart the server. |
| Phone cannot open the local rating form | Run uvicorn with `--host 0.0.0.0`, use the laptop's IP address, and allow port 8000 through the firewall. Both devices must be on the same Wi-Fi. |
