#include <iostream>
#include <string>
using namespace std;

int main() {
    int n, a[9] = {};
    cin >> n;
    for (int j = 0; j < n; j++) {
        if (!(cin >> a[j])) break;
    }
    int sum = 0, count = 0;
    for (int i = 0; i < n; i++) {
        int x = a[i];
        sum += x;
        if (x > 0) count++;
    }
    cout << sum << " " << count;
}
