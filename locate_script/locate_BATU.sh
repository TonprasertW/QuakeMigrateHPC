#!/usr/bin/bash
#SBATCH --job-name=BATU
#SBATCH --chdir=/home/wt301/SAB_SEMPORNA
#SBATCH --output=/home/wt301/SAB_SEMPORNA/logs/BATU/locate/result/output_%a.log
#SBATCH --error=/home/wt301/SAB_SEMPORNA/logs/BATU/locate/error/error_%a.log
#SBATCH --cpus-per-task=2
#SBATCH --oversubscribe
#SBATCH --mem-per-cpu=4G
#SBATCH --array=0-58%60
#SBATCH --mail-type=END
#SBATCH --mail-user=wt301@cam.ac.uk

combined_csv=locate_script/locate_outfile/combined_BATU.csv
task_id=$SLURM_ARRAY_TASK_ID
task_size=15
start=$((2 + task_size * task_id))
end=$((1 + task_size * task_id + task_size))
tmp_csv="./temporary/temporary_BATU_${task_id}.csv"

sed -n '1p' "$combined_csv" > "$tmp_csv"
for line in $(seq ${start} 1 ${end}); do
    sed -n "${line}p" "$combined_csv" >> "$tmp_csv"
done

python /home/wt301/SAB_SEMPORNA/d_locate.py --run_name=BATU --run_subname=median_8 --task_file=$tmp_csv --config=/home/wt301/SAB_SEMPORNA/config.yaml
