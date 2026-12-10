"""Local searchable address catalogue for the S028 interaction prototype."""
import re
import unicodedata

REGIONS = {
    '上海市': {'上海市': ['浦东新区', '徐汇区', '闵行区', '静安区']},
    '浙江省': {'杭州市': ['余杭区', '西湖区', '滨江区'], '宁波市': ['鄞州区', '海曙区']},
    '江苏省': {'苏州市': ['工业园区', '姑苏区', '吴中区'], '南京市': ['鼓楼区', '建邺区']},
    '北京市': {'北京市': ['朝阳区', '海淀区', '西城区']},
    '广东省': {'深圳市': ['南山区', '福田区'], '广州市': ['天河区', '越秀区']},
}
PLACES = [
    dict(id='A001', province='上海市', city='上海市', district='浦东新区', name='张江花园', street='张江路128号'),
    dict(id='A002', province='上海市', city='上海市', district='徐汇区', name='漕溪新村', street='漕溪路56号'),
    dict(id='A003', province='浙江省', city='杭州市', district='余杭区', name='西溪雅苑', street='文一西路88号'),
    dict(id='A004', province='江苏省', city='苏州市', district='工业园区', name='星湖花园', street='星湖街168号'),
    dict(id='A005', province='上海市', city='上海市', district='闵行区', name='莘松家园', street='莘松路66号'),
    dict(id='A006', province='上海市', city='上海市', district='浦东新区', name='张江科苑', street='祖冲之路100号'),
    dict(id='A007', province='上海市', city='上海市', district='静安区', name='静安公馆', street='江宁路66号'),
    dict(id='A008', province='浙江省', city='杭州市', district='西湖区', name='文新家园', street='文一路88号'),
    dict(id='A009', province='北京市', city='北京市', district='朝阳区', name='望京花园', street='望京街10号'),
    dict(id='A010', province='北京市', city='北京市', district='海淀区', name='中关村公寓', street='中关村大街20号'),
    dict(id='A011', province='广东省', city='深圳市', district='南山区', name='科技园小区', street='科苑路88号'),
    dict(id='A012', province='广东省', city='广州市', district='天河区', name='珠江新城公寓', street='华夏路18号'),
]


def normalize(value):
    value = unicodedata.normalize('NFKC', value or '').casefold()
    return re.sub(r'[\W_]+', '', value)


def address_fields(body, draft=False):
    if any(not isinstance(body.get(key, ''), str) for key in ('province', 'city', 'district', 'place_id', 'address_detail')):
        raise ValueError('地址格式无效')
    province, city, district = (body.get(k, '') for k in ('province', 'city', 'district'))
    place_id, detail = body.get('place_id', ''), str(body.get('address_detail', '')).strip()
    place = next((p for p in PLACES if p['id'] == place_id), None)
    if not draft:
        if province not in REGIONS or city not in REGIONS[province] or district not in REGIONS[province][city]:
            raise ValueError('请选择省、市、区县')
        if not place or (place['province'], place['city'], place['district']) != (province, city, district):
            raise ValueError('请搜索并选中该区县内的街道或小区')
        if not detail or len(detail) > 150:
            raise ValueError('请填写楼栋、单元、门牌等详细地址（最多150字）')
    prefix = province + (city if city != province else '') + district
    address = prefix + (f" · {place['street']}（{place['name']}）" if place else '') + (' · ' + detail if detail else '')
    return dict(province=province, city=city, district=district, place_id=place_id,
                address_detail=detail, place_name=place['name'] if place else '', address=address or '未命名房源',
                address_key=normalize(prefix + (place['street'] if place else '') + detail) if place and detail else '')


def migrate_homes(data):
    for home in data['homes']:
        if 'province' in home:
            continue
        # Original demo addresses remain readable while acquiring structured fields.
        place = next((p for p in PLACES if p['street'] in home['address']), None)
        if place:
            detail = home['address'].split(place['street'], 1)[-1] or '待补充门牌'
            home.update(address_fields(dict(place, place_id=place['id'], address_detail=detail)))
        else:
            home.update(province='', city='', district='', place_id='', address_detail=home['address'], place_name='', address_key=normalize(home['address']))
