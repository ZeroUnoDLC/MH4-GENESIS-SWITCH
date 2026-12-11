def choose_jobs(cpus, mem_gb, per_job_gb=1.5, margin_gb=0.0):
    """Compiler jobs: one per CPU, limited by memory: `per_job_gb` of RAM for each job after `margin_gb` kept for the system.
    Docker tool: 1.5 GB per job, no margin. Windows .exe (gcc 16.1 at -O1 on the game's C: cc1 peaked at ~0.7 GB): 0.75 GB per job
    and a 2 GB margin."""
    by_memory = int((mem_gb - margin_gb) / per_job_gb)
    return max(1, min(int(cpus), by_memory))
