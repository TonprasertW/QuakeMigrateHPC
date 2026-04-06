#!/usr/bin/bash
#SBATCH --job-name=#SEMPORNA
#SBATCH --chdir=/home/wt301/SAB_SEMPORNA
#SBATCH --output=/home/wt301/SAB_SEMPORNA/logs/#SEMPORNA/detect/result/output_%a.log
#SBATCH --error=/home/wt301/SAB_SEMPORNA/logs/#SEMPORNA/detect/error/error_%a.log
#SBATCH --cpus-per-task=2
#SBATCH --oversubscribe
#SBATCH --array=0-97%40
#SBATCH --mail-type=END
#SBATCH --mail-user=wt301@cam.ac.uk

python /home/wt301/SAB_SEMPORNA/b_detect.py --run_name=#SEMPORNA --task_id=$SLURM_ARRAY_TASK_ID --config=/home/wt301/SAB_SEMPORNA/config.yaml
