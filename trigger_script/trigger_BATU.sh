#!/usr/bin/bash
#SBATCH --job-name=BATU
#SBATCH --chdir=/home/wt301/SAB_SEMPORNA
#SBATCH --output=/home/wt301/SAB_SEMPORNA/logs/BATU/trigger/result/output_%a.log
#SBATCH --error=/home/wt301/SAB_SEMPORNA/logs/BATU/trigger/error/error_%a.log
#SBATCH --cpus-per-task=1
#SBATCH --oversubscribe
#SBATCH --mem-per-cpu=2G
#SBATCH --array=0-686%100
#SBATCH --mail-type=END
#SBATCH --mail-user=wt301@cam.ac.uk

python /home/wt301/SAB_SEMPORNA/c_trigger.py --run_name=BATU --run_subname=median_8 --task_id=$SLURM_ARRAY_TASK_ID --config=/home/wt301/SAB_SEMPORNA/config.yaml
