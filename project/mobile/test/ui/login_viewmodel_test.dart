import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:pos/ui/login/viewmodel/login_viewmodel.dart';

import '../helpers.dart';

void main() {
  late Tumpukan t;
  late LoginViewModel vm;

  setUp(() {
    t = Tumpukan();
    vm = LoginViewModel(t.auth);
  });

  test('login berhasil mengisi sesi tanpa galat', () async {
    expect(await vm.masuk('rina@roti.test', 'Kasir12345'), isTrue);
    expect(vm.galat, isNull);
    expect(vm.sedangMemuat, isFalse);
    expect(t.auth.pengguna?.nama, 'Rina Wulandari');
  });

  test('password salah menampilkan pesan yang sama dari server', () async {
    expect(await vm.masuk('rina@roti.test', 'salah'), isFalse);
    expect(vm.galat, 'Email atau password salah');
  });

  test('akun nonaktif menampilkan pesannya', () async {
    t.server.nonaktif.add('rina@roti.test');
    await vm.masuk('rina@roti.test', 'Kasir12345');
    expect(vm.galat, 'Akun dinonaktifkan oleh admin');
  });

  test('sedangMemuat selama request dan tidak bisa dikirim dua kali', () async {
    final status = <bool>[];
    vm.addListener(() => status.add(vm.sedangMemuat));

    final pertama = vm.masuk('rina@roti.test', 'Kasir12345');
    final kedua = await vm.masuk('rina@roti.test', 'Kasir12345');
    await pertama;

    expect(kedua, isFalse);
    expect(status, [true, false]);
    expect(t.server.log.where((l) => l == 'POST /auth/login'), hasLength(1));
  });

  test('hapusGalat mengosongkan pesan', () async {
    await vm.masuk('rina@roti.test', 'salah');
    vm.hapusGalat();
    expect(vm.galat, isNull);
  });

  test('pesan koneksi untuk ClientException', () async {
    final vmOffline = LoginViewModel(Tumpukan(klien: _ClientOffline()).auth);
    await vmOffline.masuk('rina@roti.test', 'Kasir12345');
    expect(
      vmOffline.galat,
      'Tidak dapat terhubung ke server. Periksa koneksi internet.',
    );
  });
}

class _ClientOffline extends http.BaseClient {
  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) =>
      throw http.ClientException('Connection refused', request.url);
}
