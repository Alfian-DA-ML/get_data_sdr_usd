from script.get_data import main as run_get_data


def main() -> None:
    # Run the IMF exchange rate extraction pipeline
    run_get_data()


if __name__ == "__main__":
    main()