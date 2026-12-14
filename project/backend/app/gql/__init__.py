"""GraphQL hanya baca (Strawberry, DESAIN-TEKNIS 5.3). Dinamai `gql` agar tidak
tertukar dengan pustaka `graphql` (graphql-core) yang dipakai Strawberry."""

from .schema import graphql_router, graphql_router_internal, schema

__all__ = ["graphql_router", "graphql_router_internal", "schema"]
