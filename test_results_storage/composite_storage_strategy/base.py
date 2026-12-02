from typing import Any, List

from shared.dto_contracts import TestRunResults
from test_results_storage.base import BaseStorageStrategy
from validation_engine.validation_result import ValidationResult


class CompositeStorageStrategy(BaseStorageStrategy):
    def __init__(self, strategies: List[BaseStorageStrategy]) -> None:
        self._strategies = strategies

    def initialize_storage(self, test_run_metadata: dict) -> None:
        for strategy in self._strategies:
            try:
                strategy.initialize_storage(test_run_metadata)
            except Exception as e:
                strategy_name = strategy.__class__.__name__
                print(f"[ERROR] {strategy_name} failed to initialize storage: {e}")

    def save(self, validation_result: ValidationResult) -> bool:
        successes = []
        for strategy in self._strategies:
            try:
                is_success = strategy.save(validation_result)
            except Exception as e:
                print(
                    f"An exception occurred while trying to save the data in storage: {e}"
                )
                is_success = False

            if not is_success:
                strategy_name = strategy.__class__.__name__
                print(f"[ERROR] {strategy_name} failed to save the result.")

            successes.append(is_success)

        return all(successes)

    def save_batch(self, results: List[ValidationResult]) -> bool:
        successes = []
        for strategy in self._strategies:
            try:
                is_success = strategy.save_batch(results)
            except Exception as e:
                print(
                    f"An exception occurred while trying to save the data in storage: {e}"
                )
                is_success = False

            if not is_success:
                strategy_name = strategy.__class__.__name__
                print(f"[ERROR] {strategy_name} failed to save the results.")

            successes.append(is_success)

        return all(successes)

    def get_summary(self, test_run_metadata_id: str) -> Any:
        return self._strategies[0].get_summary(test_run_metadata_id)

    def get_test_run_details(self, test_run_metadata_id: str) -> Any:
        return self._strategies[0].get_test_run_details(test_run_metadata_id)
