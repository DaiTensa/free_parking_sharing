"""
DAG de re-import Nominatim - Mode Cloud Azure (Architecture IaaS VM).

Ce DAG orchestre le re-chargement du serveur Nominatim sur une Machine Virtuelle Azure.
Il est concu pour etre declenche par 'pbf_deployment_cloud' apres un nouvel upload PBF.

Sequence :
1. Executer le script /opt/nominatim/reload.sh sur la VM via 'az vm run-command invoke'
   - Le script arrete Nominatim, telecharge le nouveau PBF depuis ADLS Bronze, relance Nominatim

Cibles Azure :
- Azure Virtual Machine 'freeparking-dev-nominatim-vm' : execute le script reload.sh
"""
from airflow.decorators import dag, task
from datetime import datetime
import os
import subprocess


@dag(
    dag_id="reload_nominatim_cloud",
    description="Re-import PBF sur la VM Nominatim Azure (IaaS)",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["nominatim", "azure", "deployment", "iaas"],
    default_args={
        "owner": "data_engineer",
        "retries": 1,
    }
)
def reload_nominatim_cloud():

    RESOURCE_GROUP = os.environ["AZURE_RESOURCE_GROUP"]
    # Nom de la VM genere par Terraform : {project_prefix}-{environment}-nominatim-vm
    NOMINATIM_VM_NAME = os.environ.get("NOMINATIM_VM_NAME", "freeparking-dev-nominatim-vm")

    @task()
    def trigger_reload_on_vm():
        """Execute le script reload.sh sur la VM via az vm run-command invoke."""
        print(f"Declenchement du re-import Nominatim sur la VM '{NOMINATIM_VM_NAME}'...")

        # Verifier que la VM existe et est en cours d'execution
        check = subprocess.run([
            "az", "vm", "show",
            "--name", NOMINATIM_VM_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--query", "powerState",
            "-o", "tsv"
        ], capture_output=True, text=True)

        if check.returncode != 0:
            raise Exception(
                f"La VM '{NOMINATIM_VM_NAME}' n'existe pas dans '{RESOURCE_GROUP}'. "
                "Assurez-vous que Terraform Phase 1 a ete execute."
            )

        power_state = check.stdout.strip()
        print(f"Etat de la VM : {power_state}")

        # Lancer le script reload.sh sur la VM (sans connexion SSH)
        result = subprocess.run([
            "az", "vm", "run-command", "invoke",
            "--name", NOMINATIM_VM_NAME,
            "--resource-group", RESOURCE_GROUP,
            "--command-id", "RunShellScript",
            "--scripts", "bash /opt/nominatim/reload.sh",
        ], capture_output=True, text=True, timeout=1800)  # timeout 30 min

        if result.returncode != 0:
            raise Exception(
                f"Echec du re-import Nominatim:\nstdout={result.stdout}\nstderr={result.stderr}"
            )

        print("Re-import Nominatim lance avec succes.")
        print(result.stdout)
        return "Nominatim VM reload triggered"

    trigger_reload_on_vm()


dag_instance = reload_nominatim_cloud()
