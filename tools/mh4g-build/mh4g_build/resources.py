def choose_jobs(cpus, mem_gb):
    """Compiler jobs: one per CPU, but the game's C needs about 1.5 GB of RAM per job."""
    return max(1, min(int(cpus), int(mem_gb / 1.5)))
