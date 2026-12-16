#include <iostream>
#include <string>
using namespace std;

int main() {
    string s;
    cin >> s;
    int length = s.size();
    int upper = 0, digit = 0;
    for (int i = 0; i < length; i++) {
        int code = s[i];
        if (code >= 65 && code <= 90) upper++;
        if (code >= 48 && code <= 57) digit++;
    }
    if (length >= 8 && upper > 0 && digit > 0) cout << "YES";
    else cout << "NO";
}
