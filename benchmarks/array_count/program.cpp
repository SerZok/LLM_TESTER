#include <iostream>
using namespace std;
int main() {
    int n, threshold;
    cin >> n >> threshold;
    int count = 0;
    for (int i = 0; i < n; i++) {
        int value;
        if (!(cin >> value)) break;
        if (value >= threshold) count++;
    }
    cout << count << "\n";
}
