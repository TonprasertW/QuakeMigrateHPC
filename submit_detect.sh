#!/usr/bin/bash
# Submit detect jobs. Reads all parameters from config.yaml.
# Usage: bash submit_detect.sh [config.yaml]

CONFIG=${1:-config.yaml}

# Read values from config.yaml
WORK_DIR=$(python3 -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['work_dir'])")
EMAIL=$(python3    -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['email'])")
ARRAY=$(python3    -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['detect']['slurm']['array'])")
CPUS=$(python3     -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['detect']['slurm']['cpus_per_task'])")
THREADS=$(python3  -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['detect']['slurm']['threads'])")
REGIONS=$(python3  -c "
import yaml, pandas as pd
c   = yaml.safe_load(open('$CONFIG'))
df  = pd.read_csv(c['paths']['regions_csv'], comment = '#')
print(' '.join(df['RegionID'].tolist()))
")

cd $WORK_DIR
JOBID1="NaN"

for regID in $REGIONS; do

    output_file="detect_script/detect_$regID.sh"
    mkdir -p detect_script/
    mkdir -p logs/$regID/detect/result
    mkdir -p logs/$regID/detect/error

    cat <<EOF > $output_file
#!/usr/bin/bash
#SBATCH --job-name=$regID
#SBATCH --chdir=$WORK_DIR
#SBATCH --output=$WORK_DIR/logs/$regID/detect/result/output_%a.log
#SBATCH --error=$WORK_DIR/logs/$regID/detect/error/error_%a.log
#SBATCH --cpus-per-task=$CPUS
#SBATCH --oversubscribe
#SBATCH --array=$ARRAY
#SBATCH --mail-type=END
#SBATCH --mail-user=$EMAIL

python $WORK_DIR/b_detect.py --run_name=$regID --task_id=\$SLURM_ARRAY_TASK_ID --config=$WORK_DIR/$CONFIG
EOF

    if [ "$JOBID1" != "NaN" ]; then
        JOBID1=$(sbatch --dependency=afterok:$JOBID1 $WORK_DIR/$output_file | awk '{print $4}')
    else
        JOBID1=$(sbatch $WORK_DIR/$output_file | awk '{print $4}')
    fi

done
