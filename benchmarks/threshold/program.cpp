#include <iostream>
using namespace std;

int main() {
    int score;
    if (!(cin >> score)) return 1;
    if (score >= 60) {
        cout << "PASS\n";
    } else {
        cout << "FAIL\n";
    }
    return 0;
}
