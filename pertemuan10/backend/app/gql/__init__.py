"""Endpoint GraphQL (Strawberry). Dinamai `gql` agar tidak tertukar dengan
library `graphql` (graphql-core) yang dipakai Strawberry."""

from .schema import graphql_router, schema

__all__ = ["graphql_router", "schema"]
