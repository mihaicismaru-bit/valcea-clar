#!/usr/bin/env python3
"""Statistici pentru Reels (și, pentru comparație, postările foto) pe FB și IG.

Citește reels.json și postate.json din ramura redactie-stare (directorul dat ca
argument) și cere metricile fiecărui obiect din Graph API. Scrie un JSON cu tot
ce a primit; metricile pe care tokenul nu le poate citi apar ca eroare.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402

IG_REEL = ['reach', 'views', 'likes', 'comments', 'shares', 'saved', 'total_interactions',
           'ig_reels_avg_watch_time', 'ig_reels_video_view_total_time']
IG_FOTO = ['reach', 'views', 'likes', 'comments', 'shares', 'saved', 'total_interactions']
FB_REEL = ['blue_reels_play_count', 'fb_reels_total_plays', 'fb_reels_replay_count',
           'post_impressions_unique', 'post_video_avg_time_watched', 'post_video_view_time',
           'post_video_likes_by_reaction_type', 'post_video_social_actions']
FB_FOTO = ['post_impressions_unique', 'post_impressions', 'post_clicks', 'post_reactions_by_type_total']


def metrici(cale, token, lista):
    rez = {}
    try:
        for m in social.graph('GET', f'{cale}/insights', token, metric=','.join(lista)).get('data', []):
            v = m.get('values') or [{}]
            rez[m['name']] = v[0].get('value') if 'values' in m else m.get('total_value', {}).get('value')
        return rez
    except RuntimeError:
        pass
    for nume in lista:  # una câte una, ca să vedem care merg
        try:
            d = social.graph('GET', f'{cale}/insights', token, metric=nume).get('data', [])
            rez[nume] = (d[0].get('values') or [{}])[0].get('value') if d else None
        except RuntimeError as e:
            rez[nume] = f'eroare: {e}'
    return rez


def camp(cale, token, campuri):
    try:
        return social.graph('GET', cale, token, fields=campuri)
    except RuntimeError as e:
        return {'eroare': str(e)}


def main():
    stare = Path(sys.argv[1])
    pagina, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    ig_id = (pagina.get('instagram_business_account') or {}).get('id')
    out = {'pagina': camp(pagina['id'], token, 'followers_count,fan_count'),
           'instagram': camp(ig_id, token, 'followers_count,media_count') if ig_id else None,
           'reels': {}, 'foto': {}}
    reels = social.citeste_json(stare / 'reels.json', {})
    for aid, v in reels.items():
        if not v.get('facebook'):
            continue
        r = {'publicat': v.get('publicat'), 'rezumat': aid.startswith('rezumat-')}
        r['ig_campuri'] = camp(v['instagram'], token, 'like_count,comments_count,permalink') if v.get('instagram') else None
        r['ig'] = metrici(v['instagram'], token, IG_REEL) if v.get('instagram') else None
        r['fb_campuri'] = camp(v['facebook'], token, 'length,permalink_url,created_time')
        r['fb'] = metrici(v['facebook'], token, FB_REEL)
        out['reels'][aid] = r
        print(aid, json.dumps(r['ig'], ensure_ascii=False)[:200], json.dumps(r['fb'], ensure_ascii=False)[:200])
    postate = social.citeste_json(stare / 'postate.json', {})
    for aid, v in list(postate.items())[-40:]:
        r = {'data': v.get('ultima_incercare')}
        if v.get('instagram'):
            r['ig_campuri'] = camp(v['instagram'], token, 'like_count,comments_count,timestamp')
            r['ig'] = metrici(v['instagram'], token, IG_FOTO)
        if v.get('facebook'):
            r['fb'] = metrici(v['facebook'], token, FB_FOTO)
            r['fb_campuri'] = camp(v['facebook'], token, 'created_time,shares,reactions.summary(true),comments.summary(true)')
        out['foto'][aid] = r
    Path('statistici').mkdir(exist_ok=True)
    Path('statistici/reels.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('gata', len(out['reels']), 'reels,', len(out['foto']), 'postări foto')


if __name__ == '__main__':
    main()
