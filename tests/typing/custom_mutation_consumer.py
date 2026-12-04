"""Type-check custom mutation declarations used by applications."""

from typing import assert_type

from general_manager.api.mutation import graph_ql_mutation
from general_manager.permission.mutation_permission import MutationPermission


class CreatePermission(MutationPermission):
    pass


@graph_ql_mutation
def bare_mutation(name: str) -> str:
    return name


@graph_ql_mutation(atomic=True)
def atomic_mutation(name: str) -> str:
    return name


@graph_ql_mutation(CreatePermission, atomic=True)
def atomic_mutation_positional_permission(name: str) -> str:
    return name


@graph_ql_mutation(permission=CreatePermission, atomic=True, using="secondary")
def atomic_mutation_keyword_permission(name: str) -> str:
    return name


assert_type(bare_mutation(name="example"), str)
assert_type(atomic_mutation(name="example"), str)
assert_type(atomic_mutation_positional_permission(name="example"), str)
assert_type(atomic_mutation_keyword_permission(name="example"), str)
