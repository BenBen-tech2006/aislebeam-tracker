#!/usr/bin/env python3
"""Nạp N thuê bao thử nghiệm vào MongoDB của Open5GS (IMSI 001010123456780 + i, IP tĩnh 10.45.1.(2+i)).
K/OPc mặc định của srsUE (chỉ dùng trong lab, không phải SIM thật)."""
import argparse, pymongo

ap = argparse.ArgumentParser()
ap.add_argument('--mongo', default='mongo')
ap.add_argument('--n', type=int, default=4)
ap.add_argument('--imsi0', default='001010123456780')
ap.add_argument('--k', default='00112233445566778899aabbccddeeff')
ap.add_argument('--opc', default='63bfa50ee6523365ff14c1f45f88737d')
a = ap.parse_args()
db = pymongo.MongoClient(f'mongodb://{a.mongo}:27017/', serverSelectionTimeoutMS=10000)['open5gs']
ambr = {'downlink': {'value': 1, 'unit': 3}, 'uplink': {'value': 1, 'unit': 3}}  # 1 Gbps
for i in range(a.n):
    imsi = str(int(a.imsi0) + i).zfill(15)
    doc = {
        'imsi': imsi, 'msisdn': [], 'imeisv': [], 'mme_host': [], 'mme_realm': [], 'purge_flag': [],
        'security': {'k': a.k, 'opc': a.opc, 'op': None, 'amf': '8000', 'sqn': 1},
        'ambr': ambr, 'subscriber_status': 0, 'operator_determined_barring': 0, 'network_access_mode': 0,
        'subscribed_rau_tau_timer': 12, 'access_restriction_data': 32,
        'slice': [{'sst': 1, 'default_indicator': True, 'session': [{
            'name': 'internet', 'type': 3, 'ambr': ambr, 'pcc_rule': [],
            'qos': {'index': 9, 'arp': {'priority_level': 8, 'pre_emption_capability': 1,
                                        'pre_emption_vulnerability': 1}},
            'ue': {'ipv4': f'10.45.1.{2 + i}'}}]}],
        'schema_version': 1, '__v': 0}
    db.subscribers.replace_one({'imsi': imsi}, doc, upsert=True)
    print('subscriber', imsi, f'10.45.1.{2 + i}')
