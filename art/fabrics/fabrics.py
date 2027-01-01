"""The cloths and leathers a Hunter's clothes can be made of. The place in this list is the number that a Hunter's sheet
stores, so new ones go at the end. mm: how wide the square is on the Hunter. It is up to twice as wide as in reality, because
real threads are too thin to be seen from where a camera stands. steep: how steep the threads are, on average. light: how much
lighter and darker they are than the cloth."""
SIZE = 512  # pixels along each side of a square


def scan(name, mm, **more):
    return dict(name=name, mm=mm, **more)


FABRICS = {
    "cotton canvas": dict(mm=44, steep=0.30, light=0.13, scan=scan("bi_stretch", 25)),
    "cotton twill": dict(mm=40, steep=0.28, light=0.10, scan=scan("terlenka", 24)),
    "denim": dict(mm=34, steep=0.38, light=0.24, scan=scan("denim_fabric_06", 24, turn=1)),
    "ripstop": dict(mm=26, steep=0.24, light=0.06),
    "nylon": dict(mm=32, steep=0.18, light=0.05, scan=scan("stretch_poplin", 20)),
    "cordura": dict(mm=30, steep=0.36, light=0.13),
    "webbing": dict(mm=26, steep=0.36, light=0.11),
    "silk": dict(mm=30, steep=0.17, light=0.07, scan=scan("crepe_satin", 20)),
    "wool": dict(mm=46, steep=0.26, light=0.14, scan=scan("caban", 30, far=2.0)),
    "tweed": dict(mm=52, steep=0.36, light=0.20, scan=scan("poly_wool_herringbone", 32)),
    "herringbone": dict(mm=40, steep=0.34, light=0.19),
    "linen": dict(mm=44, steep=0.30, light=0.12, scan=scan("rough_linen", 30)),
    "jersey": dict(mm=40, steep=0.28, light=0.10, scan=scan("jogging_melange", 26, far=0.8)),
    "rib knit": dict(mm=44, steep=0.42, light=0.15),
    "leather": dict(mm=46, steep=0.24, light=0.09, scan=scan("fabric_leather_01", 32, far=2.0)),
    "worn leather": dict(mm=70, steep=0.34, light=0.12, scan=scan("leather_red_02", 50, far=5.0)),
    "suede": dict(mm=40, steep=0.26, light=0.13, scan=scan("scuba_suede", 30, far=1.2)),
    "felt": dict(mm=40, steep=0.16, light=0.10, scan=scan("polar_fleece", 50, far=2.0)),
    "sailcloth": dict(mm=46, steep=0.44, light=0.19, scan=scan("bi_stretch", 17)),
    "sprang silk": dict(mm=26, steep=0.42, light=0.17),
}
