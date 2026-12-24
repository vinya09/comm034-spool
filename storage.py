"""Data-plane clients use a separate managed identity for the application."""
from azure.core import MatchConditions
from azure.core.exceptions import (ResourceExistsError, ResourceNotFoundError,
                                   ResourceModifiedError)
from azure.data.tables import TableClient, UpdateMode
from azure.identity import ManagedIdentityCredential
from azure.storage.blob import ContainerClient


class Storage:
    def __init__(self, account, client):
        auth = ManagedIdentityCredential(client_id=client)
        self.table = TableClient(
            endpoint=f"https://{account}.table.core.windows.net",
            table_name="CopyV1", credential=auth)
        self.shelf = ContainerClient(
            account_url=f"https://{account}.blob.core.windows.net",
            container_name="shelf", credential=auth)

    def read(self, key):
        try:
            row = self.table.get_entity(partition_key=key[:2], row_key=key)
            return row, row.metadata["etag"]
        except ResourceNotFoundError:
            return {}, None

    def write(self, key, row, tag):
        entity = dict(PartitionKey=key[:2], RowKey=key, **row)
        try:
            if tag is None:
                self.table.create_entity(entity=entity)
            else:
                self.table.update_entity(entity=entity, mode=UpdateMode.REPLACE,
                     etag=tag, match_condition=MatchConditions.IfNotModified)
            return True
        except (ResourceExistsError, ResourceModifiedError):
            return False

    def finished(self):
        return [item["RowKey"] for item in self.table.query_entities(
            query_filter="Ready eq true", select=["RowKey"])]

    def fetch(self, path):
        try:
            reader = self.shelf.download_blob(path)
            return reader.readall(), reader.properties.etag
        except ResourceNotFoundError:
            return None, None

    def put(self, path, body, tag=None):
        guard = dict(overwrite=True, etag=tag,
                     match_condition=MatchConditions.IfNotModified) if tag else {}
        try:
            self.shelf.upload_blob(name=path, data=body, **guard)
            return True
        except (ResourceExistsError, ResourceModifiedError):
            return False
