"""Bài thực hành 04 - Định danh: mô phỏng hệ thống ô tô kết nối mạng.

Chạy:  python car_naming.py          (kịch bản demo + bảng so sánh)
       python car_naming.py -i       (menu tương tác)
"""
import hashlib
import sys

NODES = [3, 9, 17, 25]
M = 5                                   # vòng Chord 2^5 = 32 định danh
GROUPS = {"G1": [3, 9], "G2": [17, 25]}  # nhóm multicast
DOMAINS = {"D1": [3, 9], "D2": [17, 25]}  # cây phân cấp: Root -> Domain -> Nút


def chord_key(car_id):
    return int(hashlib.sha1(car_id.encode()).hexdigest(), 16) % (2 ** M)


def successor_of_key(key):
    return next((n for n in NODES if n >= key), NODES[0])


def next_node(n):
    return NODES[(NODES.index(n) + 1) % len(NODES)]


def domain_of(node):
    return next(d for d, members in DOMAINS.items() if node in members)


class System:
    def __init__(self):
        self.local = {n: {} for n in NODES}     # ô tô đang ở nút: id -> địa chỉ
        self.forward = {n: {} for n in NODES}   # con trỏ chuyển tiếp: id -> nút kế
        self.home_table = {n: {} for n in NODES}  # bảng Home: id -> (nút, địa chỉ)
        self.chord = {n: {} for n in NODES}     # bảng DHT: id -> (nút, địa chỉ)
        self.tree = {x: {} for x in ["Root", *DOMAINS]}  # thư mục: id -> nút con
        self.home = {}       # id -> nút gốc (mã hóa sẵn trong định danh)
        self.location = {}   # id -> nút hiện tại (chỉ dùng cho quản lý)
        self.seq = 0

    # ---------- Yêu cầu 1: quản lý ô tô ----------
    def _new_address(self, node):
        self.seq += 1
        return f"10.0.{node}.{self.seq}"

    def add_car(self, car_id, node):
        if car_id in self.location:
            raise ValueError(f"{car_id} đã tồn tại")
        if node not in NODES:
            raise ValueError(f"Không có nút {node}")
        self.home[car_id] = node
        self._attach(car_id, node)

    def move(self, car_id, dst):
        src = self.location[car_id]
        if dst not in NODES:
            raise ValueError(f"Không có nút {dst}")
        if src == dst:
            return
        del self.local[src][car_id]
        self.forward[src][car_id] = dst
        # xóa đường đi cũ trên cây thư mục
        self.tree["Root"].pop(car_id, None)
        self.tree[domain_of(src)].pop(car_id, None)
        self._attach(car_id, dst)

    def _attach(self, car_id, node):
        addr = self._new_address(node)
        self.location[car_id] = node
        self.local[node][car_id] = addr
        self.forward[node].pop(car_id, None)   # tránh vòng lặp khi quay lại nút cũ
        self.home_table[self.home[car_id]][car_id] = (node, addr)
        self.chord[successor_of_key(chord_key(car_id))][car_id] = (node, addr)
        self.tree["Root"][car_id] = domain_of(node)
        self.tree[domain_of(node)][car_id] = node

    def remove_car(self, car_id):
        node = self.location.pop(car_id)
        del self.local[node][car_id]
        for table in (*self.forward.values(), *self.home_table.values(),
                      *self.chord.values(), *self.tree.values()):
            table.pop(car_id, None)
        del self.home[car_id]

    def address(self, car_id):
        return self.local[self.location[car_id]][car_id]

    # ---------- Yêu cầu 2: các phương pháp tìm kiếm ----------
    # Mỗi hàm trả về (địa chỉ | None, danh sách nút được liên hệ từ xa).
    def broadcast(self, car_id, src):
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        contacted = [n for n in NODES if n != src]   # gửi đồng thời tới mọi nút
        found = next((self.local[n][car_id] for n in contacted
                      if car_id in self.local[n]), None)
        return found, contacted

    def multicast(self, car_id, src):
        """Hỏi nhóm của nút nguồn trước, không thấy mới hỏi nhóm còn lại."""
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        contacted = []
        for members in sorted(GROUPS.values(), key=lambda g: src not in g):
            targets = [n for n in members if n != src]
            contacted += targets
            for n in targets:
                if car_id in self.local[n]:
                    return self.local[n][car_id], contacted
        return None, contacted

    def forwarding(self, car_id, src):
        """Bắt đầu từ tham chiếu ban đầu (nút tạo xe) rồi đi theo con trỏ."""
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        if car_id not in self.home:
            return None, []
        node = self.home[car_id]
        path = [node]
        while car_id not in self.local[node]:
            node = self.forward[node][car_id]
            path.append(node)
        return self.local[node][car_id], [n for n in path if n != src]

    def home_based(self, car_id, src):
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        if car_id not in self.home:
            return None, []
        home = self.home[car_id]
        node, addr = self.home_table[home][car_id]
        path = [home] if home != src else []
        if node not in (home, src):
            path.append(node)
        return addr, path

    def chord_lookup(self, car_id, src):
        """Chỉ dùng successor (không dùng Finger Table)."""
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        owner = successor_of_key(chord_key(car_id))
        node, path = src, []
        while node != owner:
            node = next_node(node)
            path.append(node)
        if car_id not in self.chord[owner]:
            return None, path
        target, addr = self.chord[owner][car_id]
        if target not in (owner, src):
            path.append(target)   # liên hệ nút đang chứa xe
        return addr, path

    def hierarchical(self, car_id, src):
        if car_id in self.local[src]:
            return self.local[src][car_id], []
        d = domain_of(src)
        path = [d]                                   # đi lên domain
        if car_id not in self.tree[d]:
            path.append("Root")                      # đi lên gốc
            if car_id not in self.tree["Root"]:
                return None, path
            d = self.tree["Root"][car_id]
            path.append(d)                           # đi xuống
        leaf = self.tree[d][car_id]
        path.append(leaf)
        return self.local[leaf][car_id], path


METHODS = [("Broadcast", System.broadcast), ("Multicast", System.multicast),
           ("Forwarding", System.forwarding), ("Home-based", System.home_based),
           ("Chord", System.chord_lookup), ("Hierarchical", System.hierarchical)]


def search_all(system, car_id, src):
    print(f"\nTìm {car_id} từ nút {src} (khóa Chord = {chord_key(car_id)}, "
          f"nút quản lý khóa = {successor_of_key(chord_key(car_id))})")
    for name, method in METHODS:
        addr, path = method(system, car_id, src)
        route = " , ".join(map(str, path)) if name in ("Broadcast", "Multicast") \
            else " -> ".join(map(str, path))
        print(f"  {name:<13}| liên hệ {len(path)} | {route or '(tại chỗ)'} "
              f"| {addr or 'không tìm thấy'}")


def build():
    s = System()
    for car, node in [("CAR01", 3), ("CAR02", 9), ("CAR03", 17), ("CAR04", 25)]:
        s.add_car(car, node)
    return s


def demo():
    s = build()
    print("DỮ LIỆU BAN ĐẦU")
    for car in s.location:
        print(f"  {car}: nút {s.location[car]}, địa chỉ {s.address(car)}, "
              f"khóa {chord_key(car)}")
    totals = []
    for dst in [9, 17, 25]:
        src_node = s.location["CAR01"]
        s.move("CAR01", dst)
        print(f"\n===== CAR01 di chuyển {src_node} -> {dst}, "
              f"địa chỉ mới {s.address('CAR01')} =====")
        for q in NODES:
            search_all(s, "CAR01", q)
        avg = {}
        for name, method in METHODS:
            results = [method(s, "CAR01", q) for q in NODES]
            assert all(a == s.address("CAR01") for a, _ in results), name
            avg[name] = sum(len(p) for _, p in results) / len(NODES)
        totals.append((dst, avg))

    print("\nSỐ NÚT LIÊN HỆ TRUNG BÌNH (truy vấn từ cả 4 nút)")
    print(f"{'Phương pháp':<13}" + "".join(f"{'CAR01@' + str(d):>10}" for d, _ in totals))
    for name, _ in METHODS:
        print(f"{name:<13}" + "".join(f"{a[name]:>10.2f}" for _, a in totals))


def menu():
    s = build()
    while True:
        cmd = input("\n[1] DS xe [2] Thêm [3] Di chuyển [4] Xóa [5] Tìm [0] Thoát: ")
        try:
            if cmd == "0":
                break
            if cmd == "1":
                for car in s.location:
                    print(car, "nút", s.location[car], s.address(car))
                continue
            car = input("Mã xe: ").strip().upper()
            if cmd == "2":
                s.add_car(car, int(input(f"Nút {NODES}: ")))
            elif cmd == "3":
                s.move(car, int(input(f"Nút đích {NODES}: ")))
            elif cmd == "4":
                s.remove_car(car)
            elif cmd == "5":
                search_all(s, car, int(input(f"Tìm từ nút {NODES}: ")))
        except KeyError:
            print("Không tìm thấy xe")
        except ValueError as e:
            print("Lỗi:", e)


if __name__ == "__main__":
    menu() if "-i" in sys.argv else demo()
