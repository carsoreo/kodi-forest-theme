# test stand-in for TMDb Helper's Trakt stats table
def flatten(response_json):
    return [
        {
            'name': item_k,
            'type': base_k,
            'stat': item_v,
        }
        for base_k, base_v in response_json.items()
        for item_k, item_v in base_v.items()
        if isinstance(item_v, int)
    ] if response_json else []
