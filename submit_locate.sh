#!/usr/bin/bash
# Submit locate jobs. Reads all parameters from config.yaml.
# Usage: bash submit_locate.sh <run_subname> [config.yaml]
# Example: bash submit_locate.sh median108_6

RUN_SUBNAME=${1:?"Usage: bash submit_locate.sh <run_subname> [config.yaml]"}
CONFIG=${2:-config.yaml}

# Read values from config.yaml
WORK_DIR=$(python3    -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['work_dir'])")
EMAIL=$(python3       -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['project']['email'])")
CPUS=$(python3        -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['locate']['slurm']['cpus_per_task'])")
MEM=$(python3         -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['locate']['slurm']['mem_per_cpu'])")
EVENTS_PER=$(python3  -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['locate']['slurm']['events_per_task'])")
CONCURRENT=$(python3  -c "import yaml; c=yaml.safe_load(open('$CONFIG')); print(c['locate']['slurm']['array_concurrent'])")
REGIONS=$(python3     -c "
import yaml, pandas as pd
c   = yaml.safe_load(open('$CONFIG'))
df  = pd.read_csv(c['paths']['regions_csv'], comment = '#')
print(' '.join(df['RegionID'].tolist()))
")

cd $WORK_DIR
JOBID1="NaN"

for regID in $REGIONS; do

    mkdir -p logs/$regID/locate/result
    mkdir -p logs/$regID/locate/error
    mkdir -p locate_script/locate_outfile
    mkdir -p temporary

    combined_csv="locate_script/locate_outfile/combined_$regID.csv"
    python -c "import polars as pl; lf=pl.scan_csv('outputs/runs/$regID/trigger/$RUN_SUBNAME/events/*.csv'); df=lf.collect(); df.write_csv('locate_script/locate_outfile/combined_$regID.csv')"    

    counts=$(wc -l < $combined_csv)
    counts=$((counts - 1))
    num_tasks=$(( (counts + EVENTS_PER - 1) / EVENTS_PER ))
    array_end=$((num_tasks - 1))
    output_file="${WORK_DIR}/locate_script/locate_$regID.sh"

    cat <<EOF > $output_file
#!/usr/bin/bash
#SBATCH --job-name=$regID
#SBATCH --chdir=$WORK_DIR
#SBATCH --output=$WORK_DIR/logs/$regID/locate/result/output_%a.log
#SBATCH --error=$WORK_DIR/logs/$regID/locate/error/error_%a.log
#SBATCH --cpus-per-task=$CPUS
#SBATCH --oversubscribe
#SBATCH --mem-per-cpu=$MEM
#SBATCH --array=0-${array_end}%${CONCURRENT}
#SBATCH --mail-type=END
#SBATCH --mail-user=$EMAIL

combined_csv=${combined_csv}
task_id=\$SLURM_ARRAY_TASK_ID
task_size=$EVENTS_PER
start=\$((2 + task_size * task_id))
end=\$((1 + task_size * task_id + task_size))
tmp_csv="./temporary/temporary_${regID}_\${task_id}.csv"

sed -n '1p' "\$combined_csv" > "\$tmp_csv"
for line in \$(seq \${start} 1 \${end}); do
    sed -n "\${line}p" "\$combined_csv" >> "\$tmp_csv"
done

python $WORK_DIR/d_locate.py --run_name=$regID --run_subname=$RUN_SUBNAME --task_file=\$tmp_csv --config=$WORK_DIR/$CONFIG
EOF

    if [ "$JOBID1" != "NaN" ]; then
        JOBID1=$(sbatch --dependency=afterok:$JOBID1 $output_file | awk '{print $4}')
    else
        JOBID1=$(sbatch $output_file | awk '{print $4}')
    fi

done
