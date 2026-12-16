#include <iostream>
using namespace std;
int main() {
    int a, b, c;
    cin >> a >> b >> c;
    if (a + b > c && a + c > b && b + c > a) {
        if (a == b && b == c) cout << "EQUILATERAL\n";
        else if (a == b || a == c || b == c) cout << "ISOSCELES\n";
        else cout << "SCALENE\n";
    } else cout << "INVALID\n";
}
