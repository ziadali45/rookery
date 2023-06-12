import pytest

from rookery import errors


@pytest.mark.parametrize(
    ("error_type", "code", "exit_status"),
    [
        (errors.InvalidInputError, "invalid_input", 2),
        (errors.NotFoundError, "not_found", 1),
        (errors.ConflictError, "conflict", 1),
        (errors.StateTransitionError, "invalid_transition", 1),
        (errors.PermissionRuleError, "not_permitted", 1),
        (errors.StorageError, "storage_error", 2),
        (errors.PartialAnswerError, "partial_answer", 1),
    ],
)
def test_error_codes_and_exit_statuses(
    error_type: type[errors.RookeryError], code: str, exit_status: int
) -> None:
    error = error_type("something specific went wrong")
    assert error.code == code
    assert error.exit_status == exit_status
    assert error.message == "something specific went wrong"
    assert str(error) == "something specific went wrong"


def test_all_errors_share_the_base_class() -> None:
    for name in dir(errors):
        obj = getattr(errors, name)
        if isinstance(obj, type) and issubclass(obj, Exception) and obj is not Exception:
            assert issubclass(obj, errors.RookeryError), name
