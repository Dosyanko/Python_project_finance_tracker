class AppException(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)

class NotFoundError(AppException):
    pass

class ConflictError(AppException):
    pass

class ValidationError(AppException):
    pass

class AuthenticationError(AppException):
    pass

class UserAlreadyExistsError(ConflictError):
    pass

class InvalidCredentialsError(AuthenticationError):
    pass

class WalletNotFoundError(NotFoundError):
    pass

class CategoryNotFoundError(NotFoundError):
    pass

class CategoryAlreadyExistsError(ConflictError):
    pass

class CategoryInUseError(ConflictError):
    pass

class TransactionNotFoundError(NotFoundError):
    pass

class BudgetNotFoundError(NotFoundError):
    pass

class InsufficientFundsError(ValidationError):
    pass

class InvalidTransactionTypeError(ValidationError):
    pass

class InvalidBudgetCategoryError(ValidationError):
    pass