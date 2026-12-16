#include <iostream>
#include <string>
using namespace std;

int main() {
    int n, a[9] = {};
    cin >> n;
    for (int j = 0; j < n; j++) {
        if (!(cin >> a[j])) break;
    }
    int low = a[0], high = a[0];
    for (int i = 1; i < n; i++) {
        int x = a[i];
        if (x < low) low = x;
        if (x > high) high = x;
    }
    cout << low << " " << high;
}
