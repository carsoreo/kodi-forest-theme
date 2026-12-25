# test stand-in for TMDb Helper's Trakt sync data
class SyncData:
    def is_inprogress_show(self, tmdb_id, aired_episodes, watched_episodes):
        if aired_episodes <= watched_episodes:
            return False
        return True
