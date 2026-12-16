#include <iostream>
#include <string>
using namespace std;

int main() {
    int n, a[9] = {};
    cin >> n;
    int key;
    cin >> key;
    for (int j = 0; j < n; j++) {
        if (!(cin >> a[j])) break;
    }
    int lo = 0, hi = n - 1;
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        int x = a[mid];
        if (x == key) { cout << "YES"; return 0; }
        if (x < key) lo = mid + 1;
        else hi = mid - 1;
    }
    cout << "NO";
}
