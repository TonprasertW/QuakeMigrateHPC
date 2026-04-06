#!/usr/bin/bash
# Submit trigger jobs. Reads all parameters from config.yaml.
# Usage: bash submit_trigger.sh <run_subname> [config.yaml]
# Example: bash submit_trigger.sh median108_6

RUN_SUBNAME=${1:?"Usage: bash submit_trigger.sh <run_subname> [config.yaml]"}
CONFIG=${2:-config.yaml}

# Read values from config.yaml
WORK_DIR=$(python3 -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['work_dir'])")
EMAIL=$(python3    -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['email'])")
ARRAY=$(python3    -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['trigger']['slurm']['array'])")
CPUS=$(python3     -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['trigger']['slurm']['cpus_per_task'])")
MEM=$(python3      -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['trigger']['slurm']['mem_per_cpu'])")
REGIONS=$(python3  -c "
import yaml, pandas as pd
c   = yaml.safe_load(open('$CONFIG'))
df  = pd.read_csv(c['paths']['regions_csv'], comment = '#')
print(' '.join(df['RegionID'].tolist()))
")

cd $WORK_DIR
JOBID1="NaN"

for regID in $REGIONS; do

    output_file="trigger_script/trigger_$regID.sh"
    mkdir -p trigger_script/
    mkdir -p logs/$regID/trigger/result
    mkdir -p logs/$regID/trigger/error

    cat <<EOF > $output_file
#!/usr/bin/bash
#SBATCH --job-name=$regID
#SBATCH --chdir=$WORK_DIR
#SBATCH --output=$WORK_DIR/logs/$regID/trigger/result/output_%a.log
#SBATCH --error=$WORK_DIR/logs/$regID/trigger/error/error_%a.log
#SBATCH --cpus-per-task=$CPUS
#SBATCH --oversubscribe
#SBATCH --mem-per-cpu=$MEM
#SBATCH --array=$ARRAY
#SBATCH --mail-type=END
#SBATCH --mail-user=$EMAIL

python $WORK_DIR/c_trigger.py --run_name=$regID --run_subname=$RUN_SUBNAME --task_id=\$SLURM_ARRAY_TASK_ID --config=$WORK_DIR/$CONFIG
EOF

    if [ "$JOBID1" != "NaN" ]; then
        JOBID1=$(sbatch --dependency=afterok:$JOBID1 $WORK_DIR/$output_file | awk '{print $4}')
    else
        JOBID1=$(sbatch $WORK_DIR/$output_file | awk '{print $4}')
    fi

done
