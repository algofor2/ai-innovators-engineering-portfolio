"""A presentation identity is separate from source authorship and task ownership."""
import os
from common import read


def presenter():
    key = os.environ.get('PORTFOLIO_PRESENTER', 'joint')
    profiles = {'joint': {'key':'joint','name':'Alperen & Mustafa'}, 'alperen': {'key':'alperen','name':'Alperen Sümeroğlu'},
                'mustafa': {'key':'mustafa','name':'Mustafa Şenoğlu'}}
    if key not in profiles:
        raise ValueError('PORTFOLIO_PRESENTER must be joint, alperen or mustafa')
    return profiles[key]
