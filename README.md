# Spool

A radio copy desk for checking the length, vocabulary and sentence openings of short scripts. The same story can fit one presenter and run long for another. The airtime estimate is a planning aid. Pacing, pauses and proper names still need a read-through.

## A first exercise

Use the three fictional scripts in `air/`. At 120 words per minute, a 20-second slot holds 40 words. Which scripts fit? Now move the pace to 150 and check the revised room. The script with the most words need not have the longest single sentence.

Use public practice material only. Vocabulary in a shared report can reveal content.

## Use the copy desk

Choose **Try three scripts**, keep all checks selected and run **Check scripts**. Select a row to read the detail. The vertical mark in each bar is the word budget. Adjust either slider to recalculate airtime. Pause time is excluded. Try **Openings** alone to see just one projection.

Only use invented public copy. The original byte stream is discarded after processing. The cache holds a sanitised first filename, SHA-256 digest, timestamp, number of bytes, token count, ranked terms, sentence openings and length statistics. Anyone can see the aggregate results. This demonstration has no user accounts. A private newsroom would need sign-in, editorial roles, retention rules and request limits.

## Run a rehearsal

Use Python 3.12 or 3.13 with a clean environment. Example for PowerShell

~~~powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
$env:REHEARSAL_SECONDS='24'
python studio.py
~~~

Visit http://127.0.0.1:5079 and try the sample files. Select Archive and transfer them. Check another file, wait for the next local timer run and reload the archive. The rehearsal keeps everything in memory until exit. Omit the interval variable for an eight-hour interval.

From another terminal run the following, with a fresh run label each time. This writes synthetic profiles into the current store. Do it after the small demonstration.

~~~text
python measure.py http://127.0.0.1:5079 .run Trial01
~~~

Each timing row represents a file. The wall time is shared across the four rows of one round. Compare medians after retaining one duration per condition and round.

## Azure deployment

Use a private working copy outside sync. Never commit state, a plan or credentials. Install Terraform 1.9 or later below version 2, Azure CLI and Python. Select an authorised subscription with Microsoft.Web, Microsoft.ManagedIdentity and Microsoft.Storage registered, permission to create resources and assign roles, and an allowed Flex region. Check the active account before setting any variables. Use an unused resource group.

~~~powershell
az account show --query name
$env:TF_VAR_subscription=az account show --query id -o tsv
$env:TF_VAR_tenant=az account show --query tenantId -o tsv
$env:TF_VAR_region='spaincentral'
$env:TF_VAR_group='rg-spool-study'
Set-Location infra
terraform init
terraform fmt -recursive -check
terraform validate
terraform plan -out=review.tfplan
terraform apply review.tfplan
terraform output -raw endpoint
~~~

Keep the state in this private folder for updates. The deployment script allows only the application file set and checks the package digest. It waits for the Azure adapter to answer. The first transfer creates the Parquet parts from tables.sql. A separate Python process runs DuckDB with a temporary working directory for each transfer or query. This isolates the native library from the Functions worker. Process startup adds latency, so the archive is designed for small bulletin collections. SQL reports read a manifest and immutable parts from private storage. A conflicting manifest write retries. Orphaned versions may need lifecycle cleanup after repeated contention. A run takes up to 80 new profiles. Scheduled runs at midnight, 08:00 and 16:00 UTC can be complemented with the archive button.

Inspect any proposed cleanup using `terraform plan -destroy`. Applying that plan removes the resource group, including all stored profiles. Only the owner should approve cleanup after archiving the evidence.

## HTTP contract

| Method | Path | Behaviour |
| --- | --- | --- |
| GET | /examples | Three original fictional scripts |
| POST | /api/cue | One UTF-8 .txt file up to 1 MiB in script and one or more check fields, each words, starts or lengths |
| POST | /api/publish | Manual transfer with X-Spool header set to desk. Eight-second interval after a refresh |
| GET | /api/archive | Aggregate SQL results and last 20 transfers |
| GET | /health | Build and storage adapter |

The browser submits up to eight scripts with at most four requests in flight. It preserves the selected order. The timing display uses words per minute, with no speech synthesis or speech recognition.
