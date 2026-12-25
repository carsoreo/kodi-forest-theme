# test stand-in for TMDb Helper's Trakt sync reader
class SyncDataType:
    def __init__(self, trakt_api):
        self.trakt_api = trakt_api

    def get_response_sync(self, *args, **kwargs):
        path = self.trakt_api.get_request_url(*args, **kwargs)
        data = self.trakt_api.get_api_request(path, headers=self.trakt_api.headers)
        if data is None:
            return
        try:
            return data.json()
        except ValueError:
            return
        except AttributeError:
            return
