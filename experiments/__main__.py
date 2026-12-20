"""Reproduce all published trials and compare the results to the snapshot."""

from experiments import check, classroom, guangdong, shared


def main():
    for trial in (classroom, shared, guangdong):
        print(f"Running {trial.__name__}", flush=True)
        trial.main()
    check.main()


if __name__ == "__main__":
    main()
